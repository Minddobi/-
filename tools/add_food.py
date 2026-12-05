"""식당 핀 · 목록 · 길안내를 지도 HTML에 붙인다.
사용: python3 tools/add_food.py tools/base/hannam-axonometric_v8.html hannam-axonometric.html
입력: tools/food/places.json (가게 이름·위치·평점·영업시간·메뉴), tools/food/graph.json (build_graph.py), tools/ref/traced.json (캡처 좌표 맞춤)"""
import sys, os, re, json, math
from shapely.geometry import Polygon, Point
from shapely.ops import nearest_points
here = os.path.dirname(os.path.abspath(__file__))
src, out = sys.argv[1], sys.argv[2]
html = open(src, encoding="utf8").read()
m = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S)
D = json.loads(m.group(1)); NX, NY = D["meta"]["north"]; HW, HH = D["meta"]["w"] / 2, D["meta"]["h"] / 2; MCX, MCY = D["meta"].get("cx", 0), D["meta"].get("cy", 0)
P = json.load(open(os.path.join(here, "ref/traced.json")))["georef"]
def to_loc(px, py):                                      # trace_reference.py와 같은 식
    S, cx, cy, rot = P; e, n = (px - cx) / S, (cy - py) / S
    c, s = math.cos(-rot), math.sin(-rot); e, n = e * c - n * s, e * s + n * c
    return e * NY + n * NX, -e * NX + n * NY
from pyproj import Transformer
_T = Transformer.from_crs(4326, 5186, always_xy=True); _o = _T.transform(D["meta"]["lon"], D["meta"]["lat"])
def ll_loc(lat, lon):                                    # 위도 · 경도 → 지도 좌표 (원점은 병원 본관, 북쪽 벡터로 회전)
    e, n = _T.transform(lon, lat); e, n = e - _o[0], n - _o[1]
    return e * NY + n * NX, -e * NX + n * NY
CATS = [["한식", "한", "#e60012", "#fff"], ["중식", "중", "#ffd400", "#1c1b1f"], ["일식", "일", "#0a4dff", "#fff"], ["양식", "양", "#00a63e", "#fff"],
        ["카페·디저트", "카", "#ff6a00", "#fff"], ["기타", "기", "#666666", "#fff"]]      # 이름, 핀 글자, 핀 색(한눈에 갈리는 원색), 글자색
polys = [Polygon(list(zip(b["p"][0][0::2], b["p"][0][1::2]))).buffer(0) for b in D["b"]]
places, dropped = [], []
for p in json.load(open(os.path.join(here, os.environ.get("HANNAM_PLACES", "food/places.json"))))["places"]:
    x, y = ll_loc(p["lat"], p["lon"]) if "lat" in p else to_loc(*p["px"])
    if abs(x - MCX) > HW - 2 or abs(y - MCY) > HH - 2: dropped.append(p["name"]); continue
    pt = Point(x, y); bi = next((i for i, g in enumerate(polys) if g.contains(pt)), -1)
    if bi < 0:                                           # 건물 밖에 찍힌 아이콘은 12 m 안의 가장 가까운 건물 안쪽으로
        d, i = min((g.distance(pt), i) for i, g in enumerate(polys))
        if d < 12:
            q = nearest_points(polys[i], pt)[0]; c = polys[i].representative_point(); l = math.hypot(c.x - q.x, c.y - q.y) or 1
            x, y, bi = q.x + (c.x - q.x) / l * 1.5, q.y + (c.y - q.y) / l * 1.5, i
    b = D["b"][bi] if bi >= 0 else None
    o = {"n": p["name"], "c": [c[0] for c in CATS].index(p["cat"]), "x": round(x, 1), "y": round(y, 1), "b": bi, "h": round(b["h"] + b["ph"], 1) if b else 0}
    if p.get("guess"): o["g"] = 1
    if p.get("verified"): o["v"] = 1
    if p.get("menus"): o["menus"] = p["menus"]
    if p.get("photo"):
        import base64, io
        from PIL import Image
        im = Image.open(os.path.join(here, "food/photos", p["photo"])).convert("RGB"); im.thumbnail((720, 720)); buf = io.BytesIO(); im.save(buf, "JPEG", quality=78)
        o["photo"] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    for k in ("memo", "hours", "tel", "naver", "google", "kind", "rate"):
        if p.get(k): o[k] = p[k]
    places.append(o)
G = json.load(open(os.path.join(here, os.environ.get("HANNAM_GRAPH", "food/graph.json"))))
def dist0(c): return min(math.hypot(c[i], c[i + 1]) for i in range(0, len(c), 2))
start = min((i for i, e in enumerate(G["e"]) if G["names"][e[2]] == ""), key=lambda i: dist0(G["e"][i][4]))   # 본관 앞 승하차 진입로
G["names"].append("병원 진입로"); G["e"][start][2] = len(G["names"]) - 1; G["start"] = start
G["sp"] = next(b for b in D["b"] if b.get("n") == "동별관")["x"]      # 출발지: 사용자가 지도에 표시한 동별관
food = json.dumps({"cats": CATS, "places": places, "graph": G}, ensure_ascii=False, separators=(",", ":"))

CSS = r'''
/* ── 메뉴바 · 식당 ── */
:root{--bar:58px;--route:#1d4ed8}
body.night{--route:#7aa7ff}
#time,#hint{display:none!important}
#fab{position:fixed;right:12px;top:calc(var(--bar) + 52px);z-index:3;display:flex;flex-direction:column;gap:8px;transition:right .3s ease}
#fab button{width:42px;height:42px;padding:0;border-radius:50%;display:flex;align-items:center;justify-content:center}
#fab button[aria-pressed=true]{background:var(--route);border-color:var(--route);color:#fff}
@media (min-width:761px){body.fopen #fab{right:calc(min(370px,94vw) + 12px)}}
#toast{position:fixed;left:50%;top:calc(var(--bar) + 54px);transform:translateX(-50%);z-index:8;background:var(--ink);color:var(--paper);padding:9px 14px;font-size:12.5px;max-width:min(420px,calc(100vw - 32px));text-align:center}
#toast[hidden]{display:none}
#food .num,#cats .num{font-family:inherit;font-variant-numeric:tabular-nums}
#bar{position:fixed;left:0;right:0;top:0;height:var(--bar);z-index:4;display:flex;align-items:stretch;background:var(--panel);border-bottom:1px solid var(--ink);overflow-x:auto;overflow-y:hidden;white-space:nowrap;scrollbar-width:none}
#bar::-webkit-scrollbar{display:none}
#bar .brand{display:flex;gap:8px;padding:0 16px;align-self:stretch;align-items:center;font-size:23px;font-weight:700;letter-spacing:-.02em;border:0;background:transparent;color:var(--ink);cursor:pointer}
#bar .brand:hover{background:transparent;color:var(--ink)}
#bar .brand span{font-size:11.5px;font-weight:500;color:var(--mute);letter-spacing:0}
#tools{position:static;display:flex;gap:0;flex-wrap:nowrap;max-width:none;margin-left:auto}
#areas{display:flex;align-items:center;gap:6px;margin:0 auto;padding:0 10px}
#areas button{height:30px;padding:0 14px;border:1px solid var(--ink);border-radius:15px;background:transparent;color:var(--ink);font-size:13px;font-weight:600}
#areas button[aria-pressed=true]{background:var(--ink);color:var(--paper)}
#areas[hidden]{display:none}
#areas+#tools{margin-left:0}
#areas[hidden]+#tools{margin-left:auto}
@media (max-width:760px){#areas{gap:3px;padding:0 2px}#areas button{padding:0 7px;font-size:11.5px;height:28px}#bar .brand{font-size:21px!important;padding:0 14px!important}#tools button{padding:0 9px}}
@media (max-width:760px){:root{--bar:52px}#bar .brand{font-size:19px}#tools button{padding:0 14px;font-size:15px}#cats button{font-size:13px;padding:4px 9px 4px 7px;gap:6px}#cats button i{width:12px;height:12px}#catsBox{pointer-events:auto;touch-action:none}}
#tools button{border:0;border-left:1px solid var(--line);background:transparent;padding:0 20px;height:100%;font-size:17px;font-weight:700}
#tools button:hover,#tools button[aria-pressed=true]{background:var(--ink);color:var(--paper)}
#tools button[hidden]{display:none}
#tools #bFood{order:-1;background:var(--ink);color:var(--paper);font-weight:700;border-left:0;padding:0 18px}
#tools #bFood:hover,#tools #bFood[aria-pressed=true]{background:var(--route);color:#fff}
#title{top:calc(var(--bar) + 50px);display:none;z-index:3;max-height:calc(100vh - 260px);overflow:auto;pointer-events:auto}
#title.open{display:block}
#list,#food{top:var(--bar)}
#catsBox{position:fixed;left:0;right:0;top:calc(var(--bar) + 10px);padding:2px 16px;overflow:hidden;pointer-events:none;z-index:2}
#cats{display:flex;gap:5px;width:max-content;will-change:transform}
#cats button{pointer-events:auto;flex:none;padding:6px 13px 6px 10px;font-size:16px;font-weight:700;display:flex;align-items:center;gap:7px}
#cats button i{width:15px;height:15px;box-shadow:0 0 0 1px var(--ink);border-radius:50%;display:block;flex:none}
#cats button .num{opacity:.6;font-size:11px}
#food{position:fixed;right:0;bottom:0;width:min(370px,94vw);background:color-mix(in srgb,var(--paper) 97%,transparent);border-left:1px solid var(--ink);transform:translateX(102%);transition:transform .3s ease;display:flex;flex-direction:column;z-index:5}
#food.open{transform:none}
body.fopen #hint{visibility:hidden}
@media (max-width:760px){body.fopen #time{visibility:hidden}}
#food header{padding:14px 16px 10px;border-bottom:1px solid var(--ink);display:flex;justify-content:space-between;align-items:flex-start;gap:10px}
#food h2{margin:0;font-size:16px}
#food.detail h2{font-size:22px;line-height:1.15;letter-spacing:-.02em}
#food header p{margin:4px 0 0;color:var(--mute);font-size:11.5px}
#food .sc{overflow:auto;flex:1}
#food header button{white-space:nowrap;flex:none}
#fl{list-style:none;margin:0;padding:0}
#fl li{display:flex;gap:11px;align-items:center;padding:9px 16px;border-bottom:1px solid var(--line);cursor:pointer}
#fl li:hover,#fl li:focus-visible{background:var(--ink);color:var(--paper);outline:0}
#fl li:hover small,#fl li:focus-visible small{color:inherit;opacity:.75}
#fl b{display:block;font-size:14px;font-weight:650}
#fl small{color:var(--mute);font-size:11.5px}
#fl .d{margin-left:auto;text-align:right;white-space:nowrap;font-size:12px}
.fpin{flex:none;width:26px;height:26px;border-radius:50%;color:#fff;font-weight:700;font-size:12.5px;display:flex;align-items:center;justify-content:center}
#fd{padding:16px;display:none}
#food.detail #fd{display:block}
#food.detail #fl{display:none}
#fd .cat{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:650}
#fd .cat em{font-style:normal;font-weight:500;color:var(--mute)}
#fd .sub{color:var(--mute);font-size:12px;margin:0}
#fd .go{margin:14px 0 0;padding:10px 12px;border:1px solid var(--ink);display:flex;align-items:baseline;gap:10px}
#fd .go b{font-size:21px}
#fd .go span{color:var(--mute)}
#fd h4{margin:16px 0 4px;font-size:10.5px;letter-spacing:.14em;color:var(--mute);font-weight:500}
#fd ol{list-style:none;margin:0;padding:0;counter-reset:s}
#fd ol li{counter-increment:s;display:grid;grid-template-columns:24px 1fr auto;gap:8px;padding:8px 0;border-bottom:1px solid var(--line);align-items:baseline;cursor:pointer}
#fd ol li::before{content:counter(s);width:20px;height:20px;border-radius:50%;background:var(--route);color:#fff;font-size:11px;font-weight:700;display:flex;align-items:center;justify-content:center;align-self:center}
#fd ol li.end::before{content:"●";background:var(--ink);color:var(--paper);font-size:8px}
#fd ol li b{font-weight:650}
#fd ol li .m{color:var(--mute);font-size:12px}
#fd dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:4px 12px}
#fd dt{color:var(--mute)}#fd dd{margin:0}
#fd .acts{display:flex;gap:8px;margin-top:16px}
#fd .acts button{flex:none;padding:10px 14px;font-weight:650}
#fd a.nv{flex:1;display:block;padding:10px 12px;text-align:center;background:var(--ink);color:var(--paper);text-decoration:none;font-weight:650}
#fd a.nv:hover{background:var(--route);color:#fff}
#fd .ph{display:block;width:100%;aspect-ratio:4/3;object-fit:cover;border:1px solid var(--line);margin:4px 0 6px}
#fd .mn{list-style:none;margin:0;padding:0}
#fd .mn li{display:flex;justify-content:space-between;align-items:baseline;gap:12px;padding:8px 0;border-bottom:1px solid var(--line)}
#fd .mn small{display:block;color:var(--mute);font-size:11.5px}
#fd .mn b{white-space:nowrap;font-weight:650}
#fd .empty{margin:2px 0 0;color:var(--mute);font-size:12px}
#fd a.nv.g{margin-top:8px;background:transparent;color:var(--ink);border:1px solid var(--ink)}
#fd a.nv.g:hover{background:var(--ink);color:var(--paper)}
#fl em.ok{font-style:normal;color:var(--route);font-weight:650}
#fl li:hover em.ok{color:inherit}
#fd .note{margin:12px 0 0;color:var(--mute);font-size:11px;line-height:1.55}
#qr{position:fixed;inset:0;z-index:9;background:#0009;display:flex;align-items:center;justify-content:center;padding:20px}
#qr[hidden]{display:none}
#qr .card{background:var(--paper);border:1px solid var(--ink);padding:20px 22px;width:min(340px,100%);text-align:center}
#qr h2{margin:0;font-size:18px}#qr p{margin:4px 0 12px;color:var(--mute);font-size:12px}
#qr svg{display:block;width:100%;height:auto;border:1px solid var(--line)}
#qr .u{margin:10px 0 14px;font-size:11.5px;word-break:break-all}
#qr button{width:100%}
@media (max-width:760px){#bar .brand{padding:0 12px}#bar .brand span{display:none}#cats button .num{display:none}#food{width:100%;top:auto;height:54vh;border-left:0;border-top:1px solid var(--ink);transform:translateY(102%)}#food.open{transform:none}}
'''
BAR_OPEN = '''<nav id="bar" aria-label="메뉴">
<button class="brand" id="bBrand" title="처음 장면 다시 보기">서울병원 맛집여지도</button>
<div id="areas" role="group" aria-label="지역"><button data-a="h">병원 근처</button><button data-a="i">이태원역 근처</button></div>
<div id="tools">
  <button id="bFood" aria-pressed="false" title="병원 둘레 식당 목록을 옆에 편다">식당 목록</button>
'''
BAR_CLOSE = '''  <button id="bReplay" hidden>처음 장면</button>
</div>
</nav>
<div id="catsBox"><div id="cats" aria-label="식당 종류"></div></div>
<div id="fab"><button id="bLoc" aria-pressed="false" aria-label="내 위치에서 출발" title="내 위치를 지도에 찍고 거기서 가는 길을 보여 준다"><svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4" fill="currentColor"/><circle cx="12" cy="12" r="8.5"/><path d="M12 1v4M12 19v4M1 12h4M19 12h4"/></svg></button><button id="bSun" aria-pressed="false" aria-label="밤 풍경 보기" title="밤 풍경 / 낮 풍경"><svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/></svg></button></div>
<div id="toast" role="status" hidden></div>
'''
URL = "https://minddobi.github.io/-/"                     # 지도가 올라가 있는 주소 (GitHub Pages)
import qrcode
_q = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=0); _q.add_data(URL); _q.make(fit=True); _m = _q.get_matrix(); _n = len(_m)
QRSVG = f'<svg viewBox="-4 -4 {_n + 8} {_n + 8}" role="img" aria-label="지도 주소 QR 코드" shape-rendering="crispEdges"><rect x="-4" y="-4" width="{_n + 8}" height="{_n + 8}" fill="#fff"/><path fill="#1c1b1f" d="' + "".join(f"M{x} {y}h1v1h-1z" for y, r in enumerate(_m) for x, v in enumerate(r) if v) + '"/></svg>'
QRBOX = f'''<div id="qr" role="dialog" aria-modal="true" aria-label="QR 코드" hidden>
  <div class="card"><h2>휴대폰으로 열기</h2><p>카메라로 찍으면 이 지도가 열린다.</p>{QRSVG}<p class="num u">{URL}</p><button id="qClose">닫기</button></div>
</div>
'''
PANEL = '''<aside id="food" aria-label="식당 목록">
  <header>
    <div><h2 id="fh"></h2><p id="fp"></p></div>
    <div style="display:flex;gap:6px"><button id="fBack" hidden>← 목록</button><button id="fClose" aria-label="닫기">닫기</button></div>
  </header>
  <div class="sc"><ul id="fl"></ul><div id="fd"></div></div>
</aside>
'''
JS = r'''
/* ───────────── 8. 식당: 핀 · 목록 · 길안내 ───────────── */
const FD = JSON.parse($('food-data').textContent), FG = FD.graph, FP = FD.places, CATS = FD.cats;
const SANS = '"PretendardMap","Pretendard","Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif', WALK = 67;   // 걷는 속도 m/분 (시속 4 km)
FG.e.forEach(e => { let s = 0; const c = e[4]; for (let i = 2; i < c.length; i += 2) s += Math.hypot(c[i] - c[i - 2], c[i + 1] - c[i - 1]); e.L = s; });
function snap(x, y, only) {                               // 가장 가까운 길 위의 점
  let best = null;
  FG.e.forEach((e, ei) => { if (only != null && ei !== only) return; const c = e[4]; let acc = 0;
    for (let i = 0; i + 3 < c.length; i += 2) { const ax = c[i], ay = c[i + 1], dx = c[i + 2] - ax, dy = c[i + 3] - ay, l2 = dx * dx + dy * dy, l = Math.sqrt(l2), t = l2 ? clamp(((x - ax) * dx + (y - ay) * dy) / l2, 0, 1) : 0, px = ax + dx * t, py = ay + dy * t, d = Math.hypot(x - px, y - py);
      if (!best || d < best.d) best = { d, ei, at: acc + l * t, p: [px, py] }; acc += l; } });
  return best;
}
function cut(e, a, b) {                                   // 길 한 토막: 시작에서 a m 지점부터 b m 지점까지
  const c = e[4], lo = Math.min(a, b), hi = Math.max(a, b), o = []; let acc = 0;
  for (let i = 0; i + 3 < c.length; i += 2) { const l = Math.hypot(c[i + 2] - c[i], c[i + 3] - c[i + 1]), s0 = acc; acc += l; if (!l || acc < lo || s0 > hi) continue;
    const at = t => [c[i] + (c[i + 2] - c[i]) * t, c[i + 1] + (c[i + 3] - c[i + 1]) * t]; if (!o.length) o.push(at(clamp((lo - s0) / l, 0, 1))); o.push(at(clamp((hi - s0) / l, 0, 1))); }
  return a > b ? o.reverse() : o;
}
const plen = p => { let s = 0; for (let i = 1; i < p.length; i++) s += Math.hypot(p[i][0] - p[i - 1][0], p[i][1] - p[i - 1][1]); return s; };
const AREA = window.__AREA || 'h';                         // 지역 고르기(combine.py가 두 지역을 한 파일에 넣었을 때만 보인다)
document.querySelectorAll('#areas button').forEach(b => { b.setAttribute('aria-pressed', b.dataset.a === AREA); b.onclick = () => window.__setArea(b.dataset.a); });
if (!window.__setArea) $('areas').hidden = true;
const SP = FG.sp, HSTART = snap(SP[0], SP[1]);               // 출발: 동별관에서 가장 가까운 길
let FSTART = HSTART, myLoc = null;
function routeTo(pl) {
  const A = FSTART, B = snap(pl.x, pl.y), eA = FG.e[A.ei], eB = FG.e[B.ei], w = e => e[3] ? 1.6 : 1, n = FG.n.length;
  const dist = new Array(n).fill(Infinity), prev = new Array(n).fill(null), done = new Array(n).fill(false);
  dist[eA[0]] = A.at * w(eA); prev[eA[0]] = [-1, 0]; if ((eA.L - A.at) * w(eA) < dist[eA[1]]) { dist[eA[1]] = (eA.L - A.at) * w(eA); prev[eA[1]] = [-1, eA.L]; }
  for (;;) { let u = -1; for (let i = 0; i < n; i++) if (!done[i] && dist[i] < Infinity && (u < 0 || dist[i] < dist[u])) u = i; if (u < 0) break; done[u] = true;
    FG.e.forEach((e, ei) => { const v = e[0] === u ? e[1] : e[1] === u ? e[0] : -1; if (v < 0 || done[v]) return; const d = dist[u] + e.L * w(e); if (d < dist[v]) { dist[v] = d; prev[v] = [u, ei]; } }); }
  const c0 = dist[eB[0]] + B.at * w(eB), c1 = dist[eB[1]] + (eB.L - B.at) * w(eB), pieces = [];
  const piece = (e, a, b) => { const pts = cut(e, a, b); if (pts.length > 1 && plen(pts) > 1) pieces.push({ name: FG.names[e[2]], st: e[3], pts }); };
  if (A.ei === B.ei && Math.abs(A.at - B.at) * w(eA) <= Math.min(c0, c1)) piece(eA, A.at, B.at);
  else { let v = c0 <= c1 ? eB[0] : eB[1]; const chain = [], endAt = v === eB[0] ? 0 : eB.L;
    while (prev[v][0] >= 0) { chain.push([prev[v][0], prev[v][1]]); v = prev[v][0]; }
    piece(eA, A.at, prev[v][1]); chain.reverse().forEach(([u, ei]) => { const e = FG.e[ei]; e[0] === u ? piece(e, 0, e.L) : piece(e, e.L, 0); }); piece(eB, endAt, B.at); }
  // 안내 문장: 길 이름이 바뀌거나 크게 꺾이는 곳에서 끊는다
  const dir = (pts, end) => { const s = end ? -1 : 1, i = end ? pts.length - 1 : 0; let j = i, acc = 0; while (pts[j + s] && acc < 9) { acc += Math.hypot(pts[j + s][0] - pts[j][0], pts[j + s][1] - pts[j][1]); j += s; }
    const a = end ? pts[j] : pts[i], b = end ? pts[i] : pts[j], l = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1; return [(b[0] - a[0]) / l, (b[1] - a[1]) / l]; };
  const steps = [], pts = [];
  pieces.forEach((pc, k) => { const L = plen(pc.pts); let ang = 0;
    if (k) { const d0 = dir(pieces[k - 1].pts, true), d1 = dir(pc.pts, false); ang = Math.atan2(d0[0] * d1[1] - d0[1] * d1[0], d0[0] * d1[0] + d0[1] * d1[1]) / RAD; }
    const last = steps[steps.length - 1];
    if (last && last.name === pc.name && last.st === pc.st && Math.abs(ang) < 45) last.len += L;
    else steps.push({ name: pc.name, st: pc.st, len: L, ang, p: pc.pts[0], d: dir(pc.pts, false) });
    pc.pts.forEach((q, i) => { if (i || !pts.length) pts.push(q); }); });
  if (!pts.length) pts.push(A.p, B.p);
  for (let k = steps.length - 2; k >= 1; k--) if (steps[k].len < 18) { const n = steps[k + 1]; n.len += steps[k].len; n.ang += steps[k].ang; n.p = steps[k].p; steps.splice(k, 1); }   // 교차로 안의 잔걸음은 다음 안내에 합친다
  for (let k = steps.length - 1; k >= 1; k--) if (steps[k].name === steps[k - 1].name && Math.abs(steps[k].ang) < 45) { steps[k - 1].len += steps[k].len; steps.splice(k, 1); }
  const dE = dir(pts, true), side = dE[0] * (pl.y - B.p[1]) - dE[1] * (pl.x - B.p[0]);
  const len = plen(pts) + B.d;
  return { pts, steps, end: B.p, off: B.d, side: B.d < 3 ? '' : side > 0 ? '왼쪽' : '오른쪽', len, min: Math.max(1, Math.round(len / WALK)) };
}
const compass = d => { const n = MT.north, a = Math.atan2(d[0] * n[1] - d[1] * n[0], d[0] * n[0] + d[1] * n[1]) / RAD; return ['북', '북동', '동', '남동', '남', '남서', '서', '북서'][((Math.round(a / 45) % 8) + 8) % 8]; };
const turnWord = a => { const s = a > 0 ? '왼쪽' : '오른쪽', m = Math.abs(a); return m < 25 ? '직진' : m < 60 ? s + ' 길로 들어서' : m < 135 ? (a > 0 ? '좌회전' : '우회전') : s + '으로 크게 돌아'; };
const roadName = s => s.st ? '계단' : s.name || '골목길';
const m10 = v => v < 15 ? Math.max(5, Math.round(v / 5) * 5) : Math.round(v / 10) * 10;
let FORD = [];
function reroute() { FP.forEach((p, i) => { p.i = i; p.R = routeTo(p); }); FORD = FP.slice().sort((a, b) => a.R.len - b.R.len); }
reroute();
const FMID = [0, 1].map(k => (FP.reduce((s, p) => s + (k ? p.y : p.x), 0) / FP.length + hosp.x[k]) / 2);   // 가게들과 병원 사이
let fsel = -1, fcat = -1, fhover = -1, fhits = [], pinA = 0;
const fshown = p => fcat === -1 || p.c === fcat;
function foodOverlay(c, ink) {
  const paper = getComputedStyle(document.body).getPropertyValue('--paper').trim(), accent = getComputedStyle(document.body).getPropertyValue('--route').trim();
  const target = intro === null ? 1 : 0; pinA += (target - pinA) * .18; if (Math.abs(target - pinA) > .01) dirty = true; else pinA = target;
  fhits = []; if (pinA < .02) return;
  c.save(); c.globalAlpha = pinA; c.lineJoin = c.lineCap = 'round';
  const yR = .4 + S.ex * GAP[1], top = p => (p.b < 0 ? S.ex * GAP[1] : p.h + S.ex * GAP[3]);
  if (fsel >= 0) {                                        // 길
    const p = FP[fsel], R = p.R, line = R.pts.map(q => project(q[0], yR, -q[1]));
    const path = () => { c.beginPath(); line.forEach((q, i) => i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1])); };
    path(); c.strokeStyle = paper; c.lineWidth = 8; c.stroke(); path(); c.strokeStyle = accent; c.lineWidth = 4.5; c.stroke();
    const e = project(R.end[0], yR, -R.end[1]), g = project(p.x, yR, -p.y);
    c.setLineDash([2, 5]); c.lineWidth = 2.5; c.beginPath(); c.moveTo(e[0], e[1]); c.lineTo(g[0], g[1]); { const o = myLoc || SP, q = project(o[0], yR, -o[1]); c.moveTo(q[0], q[1]); c.lineTo(line[0][0], line[0][1]); } c.stroke(); c.setLineDash([]);
    c.font = '700 10px ' + SANS; c.textAlign = 'center'; c.textBaseline = 'middle';
    R.steps.forEach((s, k) => { const q = project(s.p[0], yR, -s.p[1]); c.beginPath(); c.arc(q[0], q[1], 8.5, 0, 7); c.fillStyle = accent; c.fill(); c.strokeStyle = paper; c.lineWidth = 1.5; c.stroke(); c.fillStyle = '#fff'; c.fillText(k + 1, q[0], q[1] + .5); });
  }
  if (myLoc) { const q = project(myLoc[0], yR, -myLoc[1]); c.beginPath(); c.arc(q[0], q[1], 13, 0, 7); c.fillStyle = accent; c.globalAlpha = pinA * .22; c.fill(); c.globalAlpha = pinA; c.beginPath(); c.arc(q[0], q[1], 6, 0, 7); c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 2.5; c.stroke(); }
  const nv = navView().scale, Z0 = clamp(Math.sqrt(nv / 2.29), .56, 1), Z = clamp(Z0 * Math.pow(S.scale / nv, .85), Z0 * .85, 2.6), F = n => (n * Z).toFixed(1) + 'px ';      // 지도를 확대하면 핀과 이름표도 따라 커진다
  const quiet = fsel >= 0, small = narrow() && S.scale < .55;      // 길안내 중에는 다른 핀을 흐리게, 휴대폰에서 멀리 볼 때는 이름표를 접는다
  const L = FP.filter(p => fshown(p) || p.i === fsel).map(p => ({ p, a: project(p.x, top(p), -p.y) })).sort((u, v) => u.a[1] - v.a[1]);
  const on = L.findIndex(o => o.p.i === fsel); if (on >= 0) L.push(L.splice(on, 1)[0]);
  L.forEach(o => { o.hx = o.a[0]; });                      // 같은 건물에 있는 가게는 핀 머리가 겹치므로 옆으로 벌린다
  for (let it = 0; it < 6; it++) for (let i = 0; i < L.length; i++) for (let j = i + 1; j < L.length; j++) { const u = L[i], v = L[j], dy = Math.abs(u.a[1] - v.a[1]), dx = v.hx - u.hx, need = 33 * Z;
    if (dy < 27 * Z && Math.abs(dx) < need) { const m = (need - Math.abs(dx)) / 2 + .01, sg = dx > 0 || (dx === 0 && u.p.i < v.p.i) ? 1 : -1; u.hx -= sg * m; v.hx += sg * m; } }
  const boxes = [], hit = (x, y, w, h) => boxes.some(b => x < b[0] + b[2] && x + w > b[0] && y < b[1] + b[3] && y + h > b[1]);
  L.forEach(o => { const big = o.p.i === fsel; boxes.push([o.hx - 14 * Z, o.a[1] - (big ? 56 : 44) * Z, 28 * Z, (big ? 56 : 44) * Z]); });
  // 이름표: 고른 집 → 가리킨 집 → 병원에서 가까운 순으로, 겹치지 않는 것만
  const order = L.slice().sort((u, v) => (v.p.i === fsel) - (u.p.i === fsel) || (v.p.i === fhover) - (u.p.i === fhover) || u.p.R.len - v.p.R.len);
  c.textBaseline = 'middle';
  order.forEach(o => { const big = o.p.i === fsel, st = (big ? 37 : 28) * Z; c.font = '700 ' + F(big ? 18 : 16) + SANS; const w = c.measureText(o.p.n).width + 14 * Z, h = (big ? 28 : 24) * Z;
    let x = o.hx + (big ? 20 : 16) * Z, y = o.a[1] - st - h / 2; const force = big || o.p.i === fhover; if (!force && (quiet || small)) return;
    if (hit(x, y, w, h) || (big && x + w > vw - 6)) { if (!hit(o.hx - (big ? 20 : 16) * Z - w, y, w, h) || big) x = o.hx - (big ? 20 : 16) * Z - w; else if (!force) return; }
    boxes.push([x, y, w, h]); o.lab = [x, y, w, h]; });
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches, el = still ? 9e9 : performance.now() - fselT, pop = el < 420 ? 1 + .45 * Math.sin(Math.PI * el / 420) * (1 - el / 420) - .5 * Math.max(0, 1 - el / 140) : 1;
  if (fsel >= 0 && el < 2700) dirty = true;                 // 효과가 도는 동안만 다시 그린다
  L.forEach(o => { const p = o.p, big = p.i === fsel, st = (big ? 37 : 28) * Z, r = (big ? 16.5 : 13) * Z * (big ? pop : 1), col = CATS[p.c][2], x = o.a[0], y = o.a[1], hx = o.hx;
    c.globalAlpha = pinA * (quiet && !big && p.i !== fhover ? .32 : 1);
    c.strokeStyle = ink; c.lineWidth = big ? 1.6 : 1.1; c.beginPath(); c.moveTo(x, y); c.lineTo(hx, y - st + r); c.stroke(); c.fillStyle = ink; c.beginPath(); c.arc(x, y, 1.8 * Z, 0, 7); c.fill();
    c.beginPath(); c.arc(hx, y - st, r + 1.6, 0, 7); c.fillStyle = '#fff'; c.fill(); c.strokeStyle = ink; c.lineWidth = 1; c.stroke(); c.beginPath(); c.arc(hx, y - st, r, 0, 7); c.fillStyle = col; c.fill();
    if (big) { const a0 = c.globalAlpha;                    // 고른 가게: 물결 세 번, 그 뒤에는 옅은 테가 남는다
      for (let k = 0; k < 3; k++) { const t = (el - k * 500) / 1200; if (t > 0 && t < 1) { c.beginPath(); c.arc(hx, y - st, r + (4 + 30 * t) * Z, 0, 7); c.strokeStyle = col; c.lineWidth = 3 * (1 - t) + .5; c.globalAlpha = a0 * (1 - t) * .9; c.stroke(); } }
      c.globalAlpha = a0 * .28; c.beginPath(); c.arc(hx, y - st, r + 8 * Z, 0, 7); c.fillStyle = col; c.fill(); c.globalAlpha = a0;
      c.beginPath(); c.arc(hx, y - st, r + 1.6, 0, 7); c.fillStyle = '#fff'; c.fill(); c.beginPath(); c.arc(hx, y - st, r, 0, 7); c.fillStyle = col; c.fill(); }
    if (big || p.i === fhover) { c.beginPath(); c.arc(hx, y - st, r + 3.5, 0, 7); c.strokeStyle = ink; c.lineWidth = 1.6; c.stroke(); }
    c.fillStyle = CATS[p.c][3]; c.textAlign = 'center'; c.font = '700 ' + F(big ? 17 : 14) + SANS; c.fillText(CATS[p.c][1], hx, y - st + Z);
    fhits.push({ i: p.i, x: hx, y: y - st, r: r + 4, lab: o.lab });
    if (o.lab) { const [bx, by, bw, bh] = o.lab; c.fillStyle = big ? ink : paper; c.fillRect(bx, by, bw, bh); c.strokeStyle = ink; c.lineWidth = 1; c.strokeRect(bx + .5, by + .5, bw - 1, bh - 1);
      c.fillStyle = big ? paper : ink; c.textAlign = 'left'; c.font = '700 ' + F(big ? 18 : 16) + SANS; c.fillText(p.n, bx + 7 * Z, by + bh / 2 + Z); } });
  c.restore(); c.textAlign = 'left'; c.strokeStyle = c.fillStyle = ink; c.lineWidth = 1;
}
function foodHit(x, y, slop = 0) {                         // slop: 손가락으로 누를 때 넉넉하게 잡는 여유 (px). 여럿이 걸리면 가장 가까운 핀
  let best = -1, bd = 1e9;
  for (let k = fhits.length - 1; k >= 0; k--) { const h = fhits[k]; let d = Math.hypot(x - h.x, y - h.y) - h.r;
    if (h.lab) { const dx = Math.max(h.lab[0] - x, 0, x - h.lab[0] - h.lab[2]), dy = Math.max(h.lab[1] - y, 0, y - h.lab[1] - h.lab[3]); d = Math.min(d, Math.hypot(dx, dy)); }
    if (d <= slop && d < bd) { bd = d; best = h.i; } }
  return best; }
function foodHover(e) { const i = intro === null ? foodHit(e.clientX, e.clientY) : -1; if (i !== fhover) { fhover = i; dirty = true; } cv.style.cursor = i >= 0 ? 'pointer' : '';
  if (i < 0) return false; const p = FP[i], tip = $('tip'); tip.innerHTML = `${p.n} <i>${CATS[p.c][0]}</i> 걸어서 ${p.R.min}분`; tip.style.display = 'block'; tip.style.left = Math.min(e.clientX + 14, vw - 240) + 'px'; tip.style.top = e.clientY + 16 + 'px'; return true; }
const esc = s => String(s).replace(/[&<>"]/g, ch => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[ch]));
function foodChips() {
  const cnt = CATS.map((_, k) => FP.filter(p => p.c === k).length);
  $('cats').innerHTML = `<button data-c="-1" aria-pressed="${fcat === -1}">전체</button>` + CATS.map((ct, k) => cnt[k] ? `<button data-c="${k}" aria-pressed="${fcat === k}"><i style="background:${ct[2]}"></i>${ct[0]}</button>` : '').join('') + `<button data-c="-2" aria-pressed="${fcat === -2}" title="지도에서 핀을 감춘다">핀 끄기</button>`;
}
function foodList() {
  const L = FORD.filter(p => fcat < 0 || p.c === fcat);
  $('fl').innerHTML = L.map(p => `<li data-i="${p.i}" tabindex="0"><span class="fpin" style="background:${CATS[p.c][2]};color:${CATS[p.c][3]}">${CATS[p.c][1]}</span><div><b>${esc(p.n)}</b><small>${CATS[p.c][0]}${p.kind ? ', ' + esc(p.kind) : ''}${p.g ? ' (추정)' : ''}${p.v ? ' <em class="ok">직접 확인</em>' : ''}</small></div><div class="d num">${p.R.min}분<small style="display:block">${m10(p.R.len)} m</small></div></li>`).join('');
}
function foodHead() {
  const d = $('food').classList.contains('detail'); $('fBack').hidden = !d;
  const from = myLoc ? '내 위치' : '동별관';
  $('fh').textContent = d ? FP[fsel].n : (fcat >= 0 ? CATS[fcat][0] : '식당과 카페');
  $('fp').textContent = d ? CATS[FP[fsel].c][0] + (FP[fsel].kind ? ', ' + FP[fsel].kind : '') + (FP[fsel].g ? ' (추정)' : '') + (FP[fsel].v ? ' · 직접 확인한 가게' : '') : `${from}에서 걸어서 가까운 순서. 누르면 가는 길이 나온다.`;
}
function foodDetail(p) {
  const R = p.R, b = p.b >= 0 ? D.b[p.b] : null, ct = CATS[p.c], st = R.steps;
  const li = st.map((s, k) => { const nm = roadName(s), txt = k === 0 ? `${nm === '병원 진입로' ? '본관 앞 진입로' : nm}${/로$/.test(nm) ? '를' : '을'} 따라 <b>${compass(s.d)}쪽</b>으로` : `<b>${turnWord(s.ang)}</b>${Math.abs(s.ang) < 25 ? '해서' : ','} ${nm}${s.st ? '을 올라' : ' 따라'}`; return `<li data-k="${k}"><span>${txt}</span><span class="m num">${m10(s.len)} m</span></li>`; }).join('');
  const info = [['종류', ct[0] + (p.kind ? ', ' + esc(p.kind) : '') + (p.g ? ' <span style="color:var(--mute)">(아이콘과 상호로 짐작)</span>' : '')], p.rate ? ['평점', p.rate.map(r => `${esc(r[0])} <b class="num">${esc(r[1])}</b>${r[2] ? ` <span style="color:var(--mute)" class="num">(${esc(r[2])})</span>` : ''}`).join('<br>')] : null, p.hours ? ['영업', esc(p.hours)] : null, p.tel ? ['전화', esc(p.tel)] : null, null].filter(Boolean);
  const menu = `<h4>메뉴</h4>` + (p.photo || (p.menus && p.menus.length) ? `${p.photo ? `<img class="ph" src="${p.photo}" alt="${esc(p.n)} 음식 사진">` : ''}${p.menus && p.menus.length ? `<ul class="mn">${p.menus.map(m => `<li><span>${esc(m[0])}${m[2] ? `<small>${esc(m[2])}</small>` : ''}</span><b class="num">${esc(m[1] || '')}</b></li>`).join('')}</ul>` : ''}` : `<p class="empty">메뉴와 가격은 준비 중이다.</p>`);
  $('fd').innerHTML = `<div class="go" style="margin-top:0"><b class="num">걸어서 ${R.min}분</b><span class="num">${m10(R.len)} m</span></div>
<h4>${myLoc ? '내 위치' : '동별관'}에서 가는 길</h4><ol>${li}<li class="end"><span><b>도착</b>, ${R.side ? R.side + '에 ' : ''}${esc(p.n)}${R.off > 25 ? ` (길에서 ${m10(R.off)} m 안쪽)` : ''}</span><span></span></li></ol>
<h4>가게 정보</h4><dl>${info.map(r => `<dt>${r[0]}</dt><dd>${r[1]}</dd>`).join('')}</dl>
<div class="acts"><a class="nv" target="_blank" rel="noopener" href="${p.naver ? esc(p.naver) : 'https://map.naver.com/p/search/' + encodeURIComponent(p.n + ' 한남동')}">네이버 지도 보기</a><button id="bQR" aria-haspopup="dialog" title="휴대폰으로 이 지도를 여는 QR 코드">QR 보기</button></div>
${menu}`;
}
function foodFit(p) {                                     // 길 전체가 옆 목록에 가리지 않게 들어오도록
  const R = p.R, pts = R.pts.concat([[p.x, p.y]]), narrow = vw <= 760, padR = narrow ? 0 : Math.min(370, vw * .94), padB = narrow ? vh * .54 : 0;
  const to = { yaw: S.yaw, pitch: S.plan > .5 ? ISO : S.pitch, plan: 0 }, keep = { ...S }; Object.assign(S, to); const B = basis(); Object.assign(S, keep);
  let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9; pts.forEach(q => { const a = B.r[0] * q[0] - B.r[2] * q[1], b = B.u[0] * q[0] - B.u[2] * q[1]; a0 = Math.min(a0, a); a1 = Math.max(a1, a); b0 = Math.min(b0, b); b1 = Math.max(b1, b); });
  const fw = Math.max(vw - padR - (narrow ? 70 : 150), 160), fh = Math.max(vh - padB - (narrow ? 170 : 290), 120);
  to.scale = clamp(Math.min(fw / Math.max(a1 - a0, 30), fh / Math.max(b1 - b0, 30)), sIso * (narrow ? .5 : .9), sIso * 3.2);
  const ca = (a0 + a1) / 2 + padR / 2 / to.scale, cb = (b0 + b1) / 2 - (padB / 2 - (narrow ? 50 : 30)) / to.scale, det = B.r[0] * -B.u[2] - -B.r[2] * B.u[0];   // 화면 가운데가 볼 지면 점
  const x = (ca * -B.u[2] - -B.r[2] * cb) / det, y = (B.r[0] * cb - ca * B.u[0]) / det;
  to.tx = clamp(x, CX - hw, CX + hw); to.tz = clamp(-y, -CY - hh, -CY + hh); tweens = []; tween(to, 900);
}
function foodPanel(on) { $('food').classList.toggle('open', on); $('bFood').setAttribute('aria-pressed', on); document.body.classList.toggle('fopen', on); if (on) setList(false); }
let fselT = 0;                                            // 고른 시각: 핀이 튀어 오르고 물결이 퍼지는 효과의 기준
function foodSelect(i, fly) {
  if (i >= 0 && i !== fsel) fselT = performance.now(); fsel = i; dirty = true; $('food').classList.toggle('detail', i >= 0); foodHead();
  try { history.replaceState(null, '', i >= 0 ? '#' + encodeURIComponent(FP[i].n) : location.pathname + location.search); } catch (e) {}
  if (i < 0) return; if (sel >= 0) select(-1, false); foodDetail(FP[i]); foodPanel(true); $('food').querySelector('.sc').scrollTop = 0; if (fly) foodFit(FP[i]);
}
function foodEsc() { if (fsel >= 0) foodSelect(-1); else foodPanel(false); }
$('bFood').onclick = () => { const on = !$('food').classList.contains('open'); if (!on) foodSelect(-1); foodPanel(on); };
$('fClose').onclick = () => { foodSelect(-1); foodPanel(false); }; $('fBack').onclick = () => foodSelect(-1);
let catX = 0, catDrag = null, catSkip = 0, catRaf = 0;      // 분류 줄: 손가락으로 옆으로 밀어 넘긴다(브라우저 스크롤에 기대지 않고 직접 옮긴다)
function catsMore(x = catX) { const box = $('catsBox'), c = $('cats'), over = Math.max(0, c.offsetWidth + 32 - box.clientWidth); catX = clamp(x, -over, 0); c.style.transform = `translateX(${catX}px)`;
  const L = catX < -6, R = catX > -over + 6;               // 더 있는 쪽 끝 버튼이 흐려지며 잘려 보인다
  box.style.webkitMaskImage = box.style.maskImage = over < 8 ? '' : `linear-gradient(90deg,${L ? 'transparent 4px,#000 70px' : '#000 0'},${R ? '#000 calc(100% - 96px),transparent calc(100% - 6px)' : '#000 100%'})`; }
addEventListener('resize', () => catsMore()); setTimeout(catsMore, 0); setTimeout(catsMore, 1500);
$('catsBox').addEventListener('pointerdown', e => { cancelAnimationFrame(catRaf); catDrag = { x: e.clientX, x0: catX, moved: false, lx: e.clientX, lt: performance.now(), v: 0 }; });
$('catsBox').addEventListener('pointermove', e => { const d = catDrag; if (!d) return; const dx = e.clientX - d.x;
  if (!d.moved && Math.abs(dx) > 7) { d.moved = true; try { $('catsBox').setPointerCapture(e.pointerId); } catch (_) {} }
  if (d.moved) { const t = performance.now(); if (t > d.lt) d.v = .7 * (e.clientX - d.lx) / (t - d.lt) + .3 * d.v; d.lx = e.clientX; d.lt = t; catsMore(d.x0 + dx); e.stopPropagation(); } });
const catEnd = () => { const d = catDrag; catDrag = null; if (!d || !d.moved) return; catSkip = performance.now();
  let v = d.v * 16, step = () => { if (Math.abs(v) < .4) return; catsMore(catX + v); v *= .93; catRaf = requestAnimationFrame(step); }; step(); };   // 손을 떼면 조금 더 미끄러진다
$('catsBox').addEventListener('pointerup', catEnd); $('catsBox').addEventListener('pointercancel', catEnd);
$('cats').addEventListener('click', e => { const b = e.target.closest('button'); if (!b || performance.now() - catSkip < 350) return; fcat = +b.dataset.c; if (fsel >= 0 && !fshown(FP[fsel])) foodSelect(-1); foodChips(); foodList(); foodHead(); dirty = true; });
$('fl').addEventListener('click', e => { const li = e.target.closest('li'); if (li) foodSelect(+li.dataset.i, true); });
$('fl').addEventListener('keydown', e => { if (e.key === 'Enter') e.target.click(); });
$('fd').addEventListener('click', e => { const li = e.target.closest('li[data-k]'); if (!li || fsel < 0) return; const s = FP[fsel].R.steps[+li.dataset.k]; tweens = []; tween({ tx: s.p[0], tz: -s.p[1], scale: Math.max(S.scale, sIso * 2.4) }, 600); });
const qrShow = on => { $('qr').hidden = !on; if (on) $('qClose').focus(); };
$('fd').addEventListener('click', e => { if (e.target.closest('#bQR')) qrShow(true); }); $('qClose').onclick = () => qrShow(false); $('qr').addEventListener('click', e => { if (e.target === $('qr')) qrShow(false); });
$('fd').addEventListener('click', e => { const b = e.target.closest('#fShare'); if (!b) return; const done = () => { b.textContent = '링크를 복사했다'; setTimeout(() => { b.textContent = '이 가게 링크 복사'; }, 1800); };
  navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(location.href).then(done, () => prompt('이 주소를 복사하세요', location.href)) : prompt('이 주소를 복사하세요', location.href); });
// 내 위치: 지도 범위 안이면 점을 찍고 거기서 출발하는 길로 바꾼다
let toastT = 0; const toast = msg => { const t = $('toast'); t.textContent = msg; t.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { t.hidden = true; }, 4200); };
function setStart(loc) { myLoc = loc; FSTART = loc ? snap(loc[0], loc[1]) : HSTART; $('bLoc').setAttribute('aria-pressed', !!loc); reroute(); foodList(); foodHead(); if (fsel >= 0) { foodDetail(FP[fsel]); foodFit(FP[fsel]); } dirty = true; }
$('bLoc').onclick = () => {
  if (myLoc) { setStart(null); toast('동별관에서 출발하는 길로 돌아왔다'); return; }
  if (!navigator.geolocation) { toast('이 브라우저는 위치를 알려 주지 않는다'); return; }
  toast('위치를 찾는 중');
  navigator.geolocation.getCurrentPosition(g => { const e = (g.coords.longitude - MT.lon) * Math.cos(MT.lat * RAD) * 111320, n = (g.coords.latitude - MT.lat) * 110574, x = e * MT.north[1] + n * MT.north[0], y = -e * MT.north[0] + n * MT.north[1];
    if (Math.abs(x - CX) > hw || Math.abs(y - CY) > hh) { toast('지도 범위 밖에 있어서 동별관에서 출발하는 길을 보여 준다'); return; }
    setStart([x, y]); toast('내 위치에서 출발하는 길로 바꿨다'); if (fsel < 0) { tweens = []; tween({ tx: x, tz: -y, scale: Math.max(S.scale, sIso * 1.8) }, 800); } },
    err => toast(err.code === 1 ? '위치 권한이 꺼져 있다. 브라우저 설정에서 위치를 허용하면 쓸 수 있다' : '위치를 찾지 못했다'), { enableHighAccuracy: true, timeout: 10000, maximumAge: 15000 });
};
// 낮 / 밤
let sunA = 0; $('bSun').onclick = () => { const to = minutes > 1080 || minutes < 420 ? NOON : 1260, from = minutes, t0 = performance.now(); cancelAnimationFrame(sunA); $('bSun').setAttribute('aria-pressed', to !== NOON); $('bSun').setAttribute('aria-label', to === NOON ? '밤 풍경 보기' : '낮 풍경 보기');
  const step = () => { const k = ease((performance.now() - t0) / 1400); setClock(Math.round(lerp(from, to, k) / 5) * 5); if (k < 1) sunA = requestAnimationFrame(step); }; step(); };
$('bBrand').onclick = e => { e.stopPropagation(); foodSelect(-1); foodPanel(false); setTimeout(startIntro, 0); };
foodChips(); foodList(); foodHead();
'''
INTRO = r'''// 처음 장면: 해 질 녘에서 밤, 아침을 지나 한낮까지 하루가 흐르는 동안 한 바퀴 돌고, 길이 잘 보이는 방향에 멈춘다. 그다음 핀이 나온다.
const NAVV = { yaw: -9.2, pitch: 50 }, INTRO_S = 8, ZIN = 3.6, NOON = 780, SEEN = 'hannam-intro-seen';
const narrow = () => vw <= 760;
function fitAll() {                                        // 병원과 모든 가게가 메뉴바 · 분류 줄 아래에 다 들어오는 자리
  const keep = { ...S }; Object.assign(S, { yaw: NAVV.yaw, pitch: NAVV.pitch, plan: 0 }); const B = basis(); Object.assign(S, keep);
  const pts = FP.map(p => [p.x, p.y]).concat([[hosp.x[0], hosp.x[1]], [0, 0]]);
  let a0 = 1e9, a1 = -1e9, b0 = 1e9, b1 = -1e9; pts.forEach(q => { const a = B.r[0] * q[0] - B.r[2] * q[1], b = B.u[0] * q[0] - B.u[2] * q[1]; a0 = Math.min(a0, a); a1 = Math.max(a1, a); b0 = Math.min(b0, b); b1 = Math.max(b1, b); });
  const low = vh <= 500, top = low ? 142 : narrow() ? 150 : 185, bot = low ? 14 : narrow() ? 90 : 46, side = low ? 70 : narrow() ? 46 : 215, scale = Math.min((vw - side * 2) / (a1 - a0), (vh - top - bot) / (b1 - b0));
  const ca = (a0 + a1) / 2, cb = (b0 + b1) / 2 + (top - bot) / 2 / scale, det = B.r[0] * -B.u[2] - -B.r[2] * B.u[0];
  return { yaw: NAVV.yaw, pitch: NAVV.pitch, scale, tx: (ca * -B.u[2] - -B.r[2] * cb) / det, tz: -(B.r[0] * cb - ca * B.u[0]) / det, plan: 0, ex: 0 }; }
const navView = fitAll;                                    // 끝 장면: 넓은 화면에서도 가게와 병원이 화면에 꽉 차게
const seen = () => { try { localStorage.setItem(SEEN, '1'); } catch (e) {} };
function setClock(m) { minutes = m; $('t').value = m; setSun(); }
function startIntro() { tweens = []; sel = -1; Object.assign(S, navView(), { yaw: NAVV.yaw - 360, pitch: 30 }); intro = performance.now(); introStep(0); dirty = shDirty = true; }
function stopIntro() { if (intro === null) return; intro = null; S.yaw = ((S.yaw + 180) % 360 + 360) % 360 - 180; setClock(NOON); seen(); tween(navView(), 600); }   // 도중에 끊겨도 늘 기본 화면에서 시작
function introStep(t) {
  const k = clamp(t / INTRO_S, 0, 1), v = navView();
  const zi = ease(k / .22), zo = easeIO((k - .2) / .8);      // 병원으로 다가갔다가(줌인) 돌면서 물러난다(줌아웃)
  S.yaw = NAVV.yaw - 360 * (1 - easeIO((k - .12) / .88)); S.pitch = lerp(30, NAVV.pitch, ease((k - .5) / .5));
  S.scale = v.scale * Math.pow(ZIN, lerp(.72, 1, zi) * (1 - zo)); S.tx = lerp(hosp.x[0], v.tx, zo); S.tz = lerp(-hosp.x[1], v.tz, zo); S.plan = S.ex = 0;
  setClock(Math.round(((1080 + 1140 * k) % 1440) / 5) * 5 % 1440);          // 18:00 → 밤 → 13:00
  shDirty = true; if (k >= 1) { intro = null; S.yaw = NAVV.yaw; setClock(NOON); seen(); }
}
'''
def rep(s, a, b, n=1):
    assert s.count(a) == n, (s.count(a), a[:70]); return s.replace(a, b)
h = html
if "CX = MT.cx" not in h: h = rep(h, "const PL = 6, hw = W / 2, hh = H / 2;", "const PL = 6, hw = W / 2, hh = H / 2, CX = 0, CY = 0;")
h = rep(h, "</style>", CSS + "</style>")
h = re.sub(r"<title>.*?</title>", "<title>서울병원 맛집여지도</title>", h, count=1)
h = rep(h, "@media (max-width:760px){#title h1{font-size:22px}#tools{top:auto;bottom:112px;max-width:none;left:12px;right:12px;justify-content:center}}", "@media (max-width:760px){#title h1{font-size:22px}}")
h = rep(h, '<div id="tools">\n', BAR_OPEN)
h = rep(h, '  <button id="bReplay" title="처음 장면 다시 보기">처음 장면</button>\n</div>\n', BAR_CLOSE)
for b in ("bPlan", "bEx", "bList", "bHome", "bDay"): h = rep(h, f'<button id="{b}" ', f'<button id="{b}" hidden ')
h = re.sub(r"function startIntro\(\) \{.*?\n(?=function tween\()", lambda _: INTRO, h, count=1, flags=re.S); assert "NAVV" in h
h = rep(h, "if (matchMedia('(prefers-reduced-motion: reduce)').matches) Object.assign(S, { yaw: HOME.yaw, pitch: HOME.pitch, scale: homeScale(), tx: HOME.tx, tz: HOME.tz, plan: 0 }); else startIntro();",
        "{ const deep = FP.findIndex(p => p.n === decodeURIComponent(location.hash.slice(1)));\n  if (deep >= 0 || matchMedia('(prefers-reduced-motion: reduce)').matches) Object.assign(S, navView()); else startIntro();\n  if (deep >= 0) setTimeout(() => foodSelect(deep, true), 400); }")
h = rep(h, '<div id="tip"></div>', PANEL + QRBOX + '<div id="tip"></div>')
h = rep(h, "건물을 누르면 층수와 출처가 나온다</div>", "핀을 누르면 걸어가는 길이 나온다</div>")
end = h.index("</script>", h.index('<script id="data"')) + len("</script>")
h = h[:end] + '\n<script id="food-data" type="application/json">' + food.replace("</", "<\\/") + "</script>" + h[end:]
h = rep(h, "if (moved < 5 && e.type === 'pointerup') clickAt(e); };", "if (moved < (e.pointerType === 'mouse' ? 5 : 22) && e.type === 'pointerup') clickAt(e); };")   # 손가락은 누르는 동안 조금 미끄러진다
# 병원 옥상 간판: 실제 사진처럼 왼쪽 파란 SCH 판 + 갈색 가로 루버 위 흰 글자
i0 = h.index("  x.fillStyle = '#8f3d2e'; x.fillRect(0, 0, 1024, Hh);"); i1 = h.index("  const im = x.getImageData(0, 0, 1024, Hh)")
h = h[:i0] + """  x.fillStyle = '#8a5338'; x.fillRect(0, 0, 1024, Hh); x.strokeStyle = '#6a3d28'; x.lineWidth = 3;
  for (let j = 7; j < Hh; j += 13) { x.beginPath(); x.moveTo(0, j); x.lineTo(1024, j); x.stroke(); }                 // 가로 루버
  x.fillStyle = '#2459b8'; x.fillRect(0, 0, 268, Hh);                                                                 // 파란 SCH 판
  x.fillStyle = '#fff'; x.textBaseline = 'middle'; x.textAlign = 'center'; x.font = '900 112px "Arial Black","Helvetica Neue",Arial,sans-serif'; x.fillText('SCH', 134, Hh / 2 + 6, 216);
  x.font = '900 118px "Pretendard","Apple SD Gothic Neo","Noto Sans KR","Malgun Gothic",sans-serif'; x.fillText('순천향대학교병원', 646, Hh / 2 + 6, 690);
""" + h[i1:]
h = rep(h, "  // 방위표: 북쪽 화살표\n", "  foodOverlay(c, ink);\n  // 방위표: 북쪽 화살표\n")
h = rep(h, "function hover(e) { if (intro !== null) return; const i = pick(", "function hover(e) { if (!foodHover(e)) $('tip').style.display = 'none'; return; const i = pick(")
h = rep(h, "function clickAt(e) { const i = pick(e.clientX, e.clientY); select(i, false); }",
        "function clickAt(e) { const f = foodHit(e.clientX, e.clientY, e.pointerType === 'mouse' ? 0 : 18); if (f >= 0) { $('tip').style.display = 'none'; foodSelect(f, true); } }")
h = rep(h, "else if (k === 'Escape') { setList(false); } });", "else if (k === 'Escape') { if (!$('qr').hidden) qrShow(false); else if ($('list').classList.contains('open')) setList(false); else foodEsc(); } });")
h = rep(h, "function setList(on) { $('list').classList.toggle('open', on);", "function setList(on) { if (on) { foodSelect(-1); foodPanel(false); } $('list').classList.toggle('open', on);")
h = rep(h, "if (e.target.closest && e.target.closest('#list')) return;", "if (e.target.closest && e.target.closest('#list,#food')) return;")
h = rep(h, "rows(); window.addEventListener('resize', resize); resize();", JS + "rows(); window.addEventListener('resize', resize); resize();")
h = rep(h, "S.yaw -= da; pinch", "S.yaw += da; pinch")              # 두 손가락 회전: 손가락이 도는 쪽으로 지도가 돈다
h = rep(h, "window.__map = { S, D, startIntro,", "window.__map = { S, D, FP, foodSelect, get myLoc() { return myLoc; }, startIntro,")
h = h.replace('"Pretendard","Apple SD Gothic Neo"', '"PretendardMap","Pretendard","Apple SD Gothic Neo"')
import base64 as _b64, io as _io
from fontTools import subset as _ss
from fontTools.ttLib import TTFont as _TT
def _face(fn, weight):
    f = _TT(os.path.join(here, "fonts", fn)); o = _ss.Options(); o.flavor = "woff"; o.layout_features = ["*"]; o.name_IDs = [1, 2]; o.notdef_outline = True
    sb = _ss.Subsetter(o); sb.populate(text="".join(sorted(set(h) | set(map(chr, range(32, 127)))))); sb.subset(f); buf = _io.BytesIO(); f.flavor = "woff"; f.save(buf)
    return '@font-face{font-family:"PretendardMap";font-weight:%s;font-style:normal;font-display:swap;src:url(data:font/woff;base64,%s) format("woff")}' % (weight, _b64.b64encode(buf.getvalue()).decode())
# 프리텐다드: 본문(Medium) · 굵게(Bold) · 아주 굵게(ExtraBold) 세 굵기를 넣는다. 기기에 깔린 Pretendard와 섞이지 않게 이름을 따로 붙인다.
FONT = "<style>" + _face("Pretendard-Medium.otf", "100 550") + _face("Pretendard-Bold.otf", "551 750") + _face("Pretendard-ExtraBold.otf", "751 900") + "</style>\n"
h = rep(h, 'font:13px/1.45 "PretendardMap"', 'font:14px/1.45 "PretendardMap"')
h = rep(h, "</head>", FONT + "</head>")
h = rep(h, "window.__map = {", "if (document.fonts) Promise.all([document.fonts.load('400 14px PretendardMap'), document.fonts.load('700 14px PretendardMap')]).then(() => { dirty = true; }).catch(() => {});   // 글꼴이 준비되면 이름표를 다시 그린다\nwindow.__map = {")
open(out, "w", encoding="utf8").write(h)
print("places", len(places), "dropped(범위 밖)", dropped, "| no building:", [p["n"] for p in places if p["b"] < 0], "|", os.path.getsize(out) // 1024, "KB")
