"""다듬은 지도(HTML)와 좌표 원점은 같고 범위만 다른 지도 한 장을 새로 만든다.
새 범위에 온전히 든 다듬은 건물은 그대로 쓰고, 나머지는 자동 자료(prep_data.py)로 채운다. 도로 · 보도 · 녹지는 자동 자료를 쓴다.
사용:
  HANNAM_RECT="-320,-75,135,610" python3 tools/prep_data.py raw/ it.json tools/ref/traced.json
  python3 tools/new_area.py tools/base/hannam-axonometric_v13_560x520.html it.json -320,-75,135,610 tools/base/itaewon_v1_455x685.html"""
import sys, re, json, math, random
from shapely.geometry import Polygon, box
from shapely.ops import unary_union
src, new, rect, out = sys.argv[1], sys.argv[2], [float(v) for v in sys.argv[3].split(",")], sys.argv[4]
h = open(src, encoding="utf8").read()
m = re.search(r'(<script id="data" type="application/json">)(.*?)(</script>)', h, re.S); D = json.loads(m.group(2)); N = json.load(open(new))
M = D["meta"]; ocx, ocy, ow, oh = M.get("cx", 0), M.get("cy", 0), M["w"] / 2, M["h"] / 2
O = [ocx - ow, ocy - oh, ocx + ow, ocy + oh]; R = box(*rect)
poly = lambda b: Polygon(list(zip(b["p"][0][0::2], b["p"][0][1::2]))).buffer(0)
def whole(b):
    """새 범위 안에 온전히 들고, 옛 범위의 가장자리에서 잘린 적도 없는 건물인가"""
    xs, ys = b["p"][0][0::2], b["p"][0][1::2]
    if min(xs) < rect[0] + .05 or min(ys) < rect[1] + .05 or max(xs) > rect[2] - .05 or max(ys) > rect[3] - .05: return False
    return not ((min(xs) < O[0] + .05 and O[0] > rect[0]) or (min(ys) < O[1] + .05 and O[1] > rect[1]) or (max(xs) > O[2] - .05 and O[2] < rect[2]) or (max(ys) > O[3] - .05 and O[3] < rect[3]))
keep = [b for b in D["b"] if whole(b)]; gone = [b for b in D["b"] if not whole(b) and poly(b).intersects(R)]
K = unary_union([poly(b) for b in keep])
est, remap = [], {}
for b in keep:
    if "k" in b:
        if b["k"] not in remap: remap[b["k"]] = len(est); est.append(D["est"][b["k"]])
        b["k"] = remap[b["k"]]
nkeep, added, inherited, emap = len(keep), 0, 0, {}
for b in N["b"]:
    g = poly(b)
    if g.is_empty or g.intersection(K).area > .2 * g.area: continue
    b = dict(b); b["new"] = 1                                # 자동 자료로 채운 건물(아직 다듬지 않음)
    b.pop("ex", None); b.pop("st", None)
    old = max(gone, key=lambda o: poly(o).intersection(g).area, default=None)
    if old is not None and poly(old).intersection(g).area > .5 * poly(old).area:      # 잘려 있던 건물의 온전한 윤곽: 다듬어 둔 층수 · 색을 물려받는다
        for k in ("w", "r", "cs", "n", "c"):
            if k in old: b[k] = old[k]
        if old["e"] != 1: b.update({k: old[k] for k in ("h", "f", "e", "v") if k in old}); b.pop("k", None)
        b["new"] = 2; inherited += 1
    if "k" in b:
        if b["k"] not in emap: emap[b["k"]] = len(est); est.append(N["est"][b["k"]])
        b["k"] = emap[b["k"]]
    keep.append(b); added += 1
# 색이 없는 새 건물: 가까운 다듬은 건물(없으면 옛 지도 전체)의 벽 · 지붕색 가운데 하나를 고른다(실제 색이 아니라 추정)
rng = random.Random(11); ref = [b for b in D["b"] if "new" not in b]
def borrow(b, key, pool):
    near = sorted(pool, key=lambda o: math.hypot(o["x"][0] - b["x"][0], o["x"][1] - b["x"][1]))[:24]
    wts = [1 / (1 + abs(math.log((o["a"] + 30) / (b["a"] + 30)))) for o in near]            # 크기가 비슷할수록
    return rng.choices(near, wts)[0][key]
for b in keep[nkeep:]:
    if "w" not in b: b["w"] = borrow(b, "w", [o for o in ref if "w" in o and o.get("cs")])
    if "r" not in b: b["r"] = borrow(b, "r", [o for o in ref if "r" in o])
D["b"], D["est"] = keep, est
for k in ("road", "walk", "foot", "green", "lanes", "xw", "steps", "rail"): D[k] = N[k]
M.update({"w": rect[2] - rect[0], "h": rect[3] - rect[1], "cx": (rect[0] + rect[2]) / 2, "cy": (rect[1] + rect[3]) / 2, "nb": len(keep), "nNew": added,
          "nEst": sum(1 for e in est if e["e"] == 1)})
h = h[:m.start(2)] + json.dumps(D, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + h[m.end(2):]
h = re.sub(r"가로 \d+ m × 세로 \d+ m", f"가로 {M['w']:.0f} m × 세로 {M['h']:.0f} m", h)
open(out, "w", encoding="utf8").write(h)
print(f"건물: 다듬은 것 {nkeep}, 새로 채운 것 {added}(윤곽만 바꾼 것 {inherited}) → 모두 {len(keep)}동 | {len(h) // 1024} KB")
