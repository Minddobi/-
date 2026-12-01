"""참고 지도 화면(북쪽이 위인 일반 지도 캡처)에서 건물 윤곽과 도로 띠를 읽어 온다.
사용: python3 trace_reference.py <지도 이미지> <data.json(참고 없이 만든 것)> <traced.json> [미리보기.png]
 1) 좌표 맞춤: data.json의 차도 중심선이 이미지 도로 띠의 뼈대와 가장 가깝도록 축척·회전·이동을 찾는다.
 2) 건물: 흰색(주거) / 베이지·분홍(상가·병원) 칠을 테두리로 갈라 덩어리마다 다각형으로 만든다.
 3) 도로: 흰 도로 띠의 마스크를 저장해 prep_data.py가 중심선 위치와 폭을 고치는 데 쓴다.
"""
import sys, json, math
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from skimage import measure
from shapely.geometry import Polygon

img, base, out = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(base)); NX, NY = D["meta"]["north"]
a = np.array(Image.open(img).convert("RGB")).astype(int); Hh, Ww = a.shape[:2]
mx, mn = a.max(2), a.min(2); ch = mx - mn

# ---- 화소 분류: 글자·아이콘은 가장 가까운 바탕으로 메운다 ----
unknown = (mx < 150) | (ch > 55)
unknown = ndi.binary_dilation(unknown, iterations=1)
cls = np.zeros(a.shape[:2], np.uint8)                 # 0 바닥(회색·테두리) 1 흰색 2 색칠(베이지·분홍)
cls[(mn >= 246) & (ch < 6)] = 1
cls[(ch >= 9) & (mx > 150)] = 2
idx = ndi.distance_transform_edt(unknown, return_distances=False, return_indices=True)
cls = cls[idx[0], idx[1]]
white, col = cls == 1, cls == 2

def blobs(mask, lo, hi, er=1):
    m = ndi.binary_erosion(mask, iterations=er)
    lab, n = ndi.label(m); sz = ndi.sum(m, lab, range(1, n + 1))
    good = [i + 1 for i, s in enumerate(sz) if lo <= s <= hi]
    return lab, good
labw, gw = blobs(white, 45, 9000)
labc, gc = blobs(col, 45, 40000)
bmask = ndi.binary_dilation(np.isin(labw, gw) | np.isin(labc, gc), iterations=1)
big = np.argmax(np.bincount(ndi.label(white)[0].ravel())[1:]) + 1
road = ndi.label(white)[0] == big                      # 가장 큰 흰 덩어리 = 도로 띠

# ---- 좌표 맞춤 ----
def to_px(x, y, P):
    S, cx, cy, rot = P; e, n = x * NY - y * NX, x * NX + y * NY
    c, s = math.cos(rot), math.sin(rot); e, n = e * c - n * s, e * s + n * c
    return cx + e * S, cy - n * S
def to_loc(px, py, P):
    S, cx, cy, rot = P; e, n = (px - cx) / S, (cy - py) / S
    c, s = math.cos(-rot), math.sin(-rot); e, n = e * c - n * s, e * s + n * c
    return e * NY + n * NX, -e * NX + n * NY
# 차도 중심선(data.json.aux.json)이 이미지 도로 띠의 뼈대에 가장 가깝도록 격자 탐색 후 다듬는다.
# (건물 겹침 비율은 축척이 작을수록 유리해서 쓰지 않는다.)
from skimage.morphology import skeletonize
cl = json.load(open(base + ".aux.json"))["cl"]
dt = ndi.distance_transform_edt(~skeletonize(ndi.binary_opening(road, iterations=2)))
pts = []
for c, w, k in cl:
    if k in ("service", "living_street"): continue
    xy = np.array(c).reshape(-1, 2)
    for p0, p1 in zip(xy[:-1], xy[1:]):
        for t in np.linspace(0, 1, max(1, int(np.hypot(*(p1 - p0)) / 3)), endpoint=False): pts.append(p0 + (p1 - p0) * t)
pts = np.array(pts); pe, pn = pts[:, 0] * NY - pts[:, 1] * NX, pts[:, 0] * NX + pts[:, 1] * NY
def cost(P):
    S, cx, cy, rot = P; c, s = math.cos(rot), math.sin(rot)
    px, py = cx + (pe * c - pn * s) * S, cy - (pe * s + pn * c) * S
    ok = (px >= 0) & (px < Ww - 1) & (py >= 0) & (py < Hh - 1)
    return 99 if ok.sum() < 600 else float(np.minimum(dt[py[ok].astype(int), px[ok].astype(int)] / S, 12).mean())
best, P = min((cost([S, cx, cy, math.radians(r)]), [S, cx, cy, math.radians(r)])
              for S in np.arange(1.8, 3.01, .06) for r in np.arange(-6, 6.1, 1) for cx in range(Ww // 2 - 220, Ww // 2 + 221, 8) for cy in range(Hh // 2 - 220, Hh // 2 + 221, 8))
for step in ([.02, 3, 3, .006], [.007, 1, 1, .002], [.003, .4, .4, .001]):
    improved = True
    while improved:
        improved = False
        for k in range(4):
            for sgn in (1, -1):
                Q = list(P); Q[k] += sgn * step[k]; c_ = cost(Q)
                if c_ < best - 1e-6: P, best, improved = Q, c_, True
P = [float(v) for v in P]
print("georef scale %.3f px/m, center (%.1f, %.1f), rot %.2f deg, mean road distance %.2f m" % (P[0], P[1], P[2], math.degrees(P[3]), best))

# ---- 건물 다각형 ----
def polys_of(lab, good, kind):
    res = []
    sl = ndi.find_objects(lab)
    for g in good:
        s = sl[g - 1]; y0, x0 = max(s[0].start - 3, 0), max(s[1].start - 3, 0)
        sub = lab[y0:s[0].stop + 3, x0:s[1].stop + 3] == g
        sub = ndi.binary_dilation(sub, iterations=1)
        sub = np.pad(sub, 1)
        cs = measure.find_contours(sub.astype(float), .5)
        if not cs: continue
        c = max(cs, key=len)
        p = Polygon([(x0 + q[1] - 1 + .5, y0 + q[0] - 1 + .5) for q in c])
        if not p.is_valid: p = p.buffer(0)
        if p.geom_type != "Polygon" or p.area < 30: continue
        p = p.buffer(-1.2).buffer(1.2, join_style=2)             # 가는 돌기 제거
        if p.geom_type != "Polygon" or p.is_empty: continue
        p = p.simplify(2.4)
        mrr = p.minimum_rotated_rectangle; mc = list(mrr.exterior.coords)
        w1 = math.hypot(mc[1][0] - mc[0][0], mc[1][1] - mc[0][1]); w2 = math.hypot(mc[2][0] - mc[1][0], mc[2][1] - mc[1][1])
        fill = p.area / max(mrr.area, 1)
        if min(w1, w2) < 3.2 * P[0] or max(w1, w2) / max(min(w1, w2), 1e-6) > 5.5 or fill < .6: continue   # 골목 조각·글자 찌꺼기
        if fill > .8: p = mrr                                # 거의 네모면 네모로
        res.append({"k": kind, "p": [round(v, 2) for q in list(p.exterior.coords)[:-1] for v in to_loc(q[0], q[1], P)]})
    return res
T = polys_of(labw, gw, "w") + polys_of(labc, gc, "c")
json.dump({"georef": P, "size": [Ww, Hh], "b": T}, open(out, "w"))
Image.fromarray((road * 255).astype(np.uint8)).convert("1").save(out.replace(".json", "_road.png"))
print("traced", len(T), "buildings")

if len(sys.argv) > 4:
    im = Image.fromarray(np.clip((a - 200) * 4.6, 0, 255).astype(np.uint8)); dr = ImageDraw.Draw(im, "RGBA")
    for t in T:
        r = t["p"]; dr.polygon([to_px(x, y, P) for x, y in zip(r[0::2], r[1::2])], outline=(0, 90, 255, 255) if t["k"] == "w" else (0, 150, 0, 255))
    for b in D["b"]:
        r = b["p"][0]; dr.polygon([to_px(x, y, P) for x, y in zip(r[0::2], r[1::2])], outline=(230, 0, 0, 255), fill=(230, 0, 0, 40))
    im.save(sys.argv[4])
