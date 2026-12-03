"""이미 다듬은 지도(HTML)는 그대로 두고, 넓힌 범위의 바깥 띠만 자동 자료로 채워 붙인다.
사용:
  HANNAM_RECT="-250,-265,310,175" HANNAM_HOLE="-250,-175,250,175" python3 tools/prep_data.py raw/ big.json tools/ref/traced.json
  python3 tools/extend_base.py tools/base/hannam-axonometric_v11.html big.json -250,-265,310,175 out.html
좌표 원점은 그대로 병원 본관이다. 네모가 원점에 대해 비대칭이 되므로 meta.cx, meta.cy(네모 가운데)를 넣고 스크립트의 네모 계산을 고친다."""
import sys, re, json
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
src, big, rect, out = sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3].split(",")], sys.argv[4]
h = open(src, encoding="utf8").read()
m = re.search(r'(<script id="data" type="application/json">)(.*?)(</script>)', h, re.S); D = json.loads(m.group(2)); N = json.load(open(big))
ow, oh = D["meta"]["w"] / 2, D["meta"]["h"] / 2; OLD = box(-ow, -oh, ow, oh)
poly = lambda b: unary_union([Polygon(list(zip(r[0::2], r[1::2]))).buffer(0) for r in b["p"][:1]])
# 넓어지는 변에 걸려 잘려 있던 건물은 빼고, 온전한 새 윤곽으로 바꾼다
grow = [rect[0] < -ow - .1, rect[1] < -oh - .1, rect[2] > ow + .1, rect[3] > oh + .1]     # 왼, 아래, 오른, 위
def cut(b):
    xs, ys = b["p"][0][0::2], b["p"][0][1::2]
    return (grow[0] and min(xs) < -ow + .05) or (grow[1] and min(ys) < -oh + .05) or (grow[2] and max(xs) > ow - .05) or (grow[3] and max(ys) > oh - .05)
gone = [b for b in D["b"] if cut(b)]; keep = [b for b in D["b"] if not cut(b)]
K = unary_union([poly(b) for b in keep]); G = unary_union([poly(b) for b in gone]) if gone else Polygon()
gone_k = {b["k"] for b in gone if "k" in b}
est = [e for k, e in enumerate(D["est"]) if k not in gone_k]; remap = {}
for k in range(len(D["est"])):
    if k not in gone_k: remap[k] = len(remap)
for b in keep:
    if "k" in b: b["k"] = remap[b["k"]]
added = inherited = 0
for b in N["b"]:
    g = poly(b)
    if g.is_empty or g.intersection(K).area > .2 * g.area: continue
    if g.difference(OLD).area < .5 * g.area and g.intersection(G).area < .3 * g.area: continue
    b = dict(b); b["new"] = 1                              # 새로 붙인 건물(아직 다듬지 않음)
    old = max(gone, key=lambda o: poly(o).intersection(g).area, default=None)
    if old is not None and poly(old).intersection(g).area > .5 * poly(old).area:      # 잘려 있던 건물의 온전한 윤곽: 다듬어 둔 층수 · 색을 물려받는다
        for k in ("w", "r", "cs", "n", "c"):
            if k in old: b[k] = old[k]
        if old["e"] != 1: b.update({k: old[k] for k in ("h", "f", "e", "v") if k in old}); b.pop("k", None)
        b["new"] = 2; inherited += 1
    if "k" in b: est.append(N["est"][b["k"]]); b["k"] = len(est) - 1
    keep.append(b); added += 1
# 색이 없는 새 건물: 가까운 다듬은 건물의 벽 · 지붕색을 입힌다(실제 색이 아니라 추정). 평균을 내면 탁해지므로 가까운 8동 가운데 하나를 고른다.
import math, random
rng = random.Random(7); ref = [b for b in keep if "new" not in b]
def borrow(b, key, pool):
    near = sorted(pool, key=lambda o: math.hypot(o["x"][0] - b["x"][0], o["x"][1] - b["x"][1]))[:8]
    wts = [1 / (20 + math.hypot(o["x"][0] - b["x"][0], o["x"][1] - b["x"][1])) / (1 + abs(math.log((o["a"] + 30) / (b["a"] + 30)))) for o in near]   # 가깝고 크기가 비슷할수록
    return rng.choices(near, wts)[0][key]
nw = nr = 0
for b in keep:
    if "new" not in b: continue
    if "w" not in b: b["w"] = borrow(b, "w", [o for o in ref if "w" in o and o.get("cs")] or [o for o in ref if "w" in o]); nw += 1
    if "r" not in b: b["r"] = borrow(b, "r", [o for o in ref if "r" in o]); nr += 1
D["b"], D["est"] = keep, est
for k in ("road", "walk", "foot", "green", "lanes", "xw", "steps", "rail"): D[k] = D[k] + N[k]
M = D["meta"]; M.update({"w": rect[2] - rect[0], "h": rect[3] - rect[1], "cx": (rect[0] + rect[2]) / 2, "cy": (rect[1] + rect[3]) / 2, "nb": len(keep), "nNew": added,
                         "nEst": sum(1 for e in est if e["e"] == 1)})
def rep(s, a, b):
    assert s.count(a) == 1, (s.count(a), a[:70]); return s.replace(a, b)
h = h[:m.start(2)] + json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + h[m.end(2):]
h = rep(h, "const PL = 6, hw = W / 2, hh = H / 2;", "const PL = 6, hw = W / 2, hh = H / 2, CX = MT.cx || 0, CY = MT.cy || 0;   // 네모 가운데(원점은 병원 본관)")
h = rep(h, "quad([-hw, 0, hh], [hw, 0, hh], [hw, 0, -hh], [-hw, 0, -hh], 0, 0, 1);", "quad([CX - hw, 0, hh - CY], [CX + hw, 0, hh - CY], [CX + hw, 0, -hh - CY], [CX - hw, 0, -hh - CY], 0, 0, 1);")
h = rep(h, "ringWall([-hw, -hh, hw, -hh, hw, hh, -hw, hh], -PL, 0, 0, 0, 8);", "ringWall([CX - hw, CY - hh, CX + hw, CY - hh, CX + hw, CY + hh, CX - hw, CY + hh], -PL, 0, 0, 0, 8);")
h = rep(h, "(Math.abs(Math.abs(x1) - hw) < .02 && Math.abs(x1 - x2) < .02) || (Math.abs(Math.abs(y1) - hh) < .02 && Math.abs(y1 - y2) < .02);",
        "(Math.abs(Math.abs(x1 - CX) - hw) < .02 && Math.abs(x1 - x2) < .02) || (Math.abs(Math.abs(y1 - CY) - hh) < .02 && Math.abs(y1 - y2) < .02);")
h = rep(h, "for (const x of [-hw, hw]) for (const y of [-PL, top]) for (const z of [-hh, hh])", "for (const x of [CX - hw, CX + hw]) for (const y of [-PL, top]) for (const z of [-CY - hh, -CY + hh])")
h = rep(h, "const corners = [[-hw, -hh], [hw, -hh], [hw, hh], [-hw, hh]].map(", "const corners = [[CX - hw, CY - hh], [CX + hw, CY - hh], [CX + hw, CY + hh], [CX - hw, CY + hh]].map(")
h = rep(h, "S.tx = clamp(S.tx, -hw, hw); S.tz = clamp(S.tz, -hh, hh);", "S.tx = clamp(S.tx, CX - hw, CX + hw); S.tz = clamp(S.tz, -CY - hh, -CY + hh);")
h = h.replace("가로 500 m × 세로 350 m", f"가로 {M['w']:.0f} m × 세로 {M['h']:.0f} m")
open(out, "w", encoding="utf8").write(h)
print(f"물려받은 것 {inherited}, 벽색 추정 {nw}, 지붕색 추정 {nr}"); print(f"건물: 그대로 {len(keep) - added}, 가장자리에서 잘려 있어 바꾼 것 {len(gone)} ({[b.get('n') for b in gone if b.get('n')]}), 새로 붙인 것 {added} → 모두 {len(keep)}동 | {len(h) // 1024} KB")
