"""Overture 원본 → 액소노메트릭 지도용 data.json
사용: python3 prep_data.py <parquet 폴더> <data.json> [traced.json]
   traced.json(trace_reference.py 결과)을 주면 참고 지도에서 딴 건물 윤곽과 도로 띠로 보정한다.
 - 본관 중심, 큰길 방향으로 회전한 500 x 350 m 직사각형으로 자른다.
 - 층수·높이가 없는 건물은 면적과 주변 건물로 추정한다(e=1).
 - 평지붕 시설(파라펫, 옥탑 계단실, 물탱크, 실외기)과 도로 요소를 만든다.
"""
import sys, os, json, math, random
import numpy as np
import pyarrow.parquet as pq
import shapely
from shapely import wkb
from shapely.geometry import Polygon, MultiPolygon, LineString, Point, box
from shapely.ops import unary_union
from shapely import affinity
from pyproj import Transformer
import mapbox_earcut as earcut

W, H = 500.0, 350.0
FLOOR_H = 3.2
src, out = sys.argv[1], sys.argv[2]
T = Transformer.from_crs(4326, 5186, always_xy=True)
rd = lambda n: pq.read_table(os.path.join(src, n + ".parquet")).to_pylist()
proj = lambda g: shapely.transform(g, lambda a: np.column_stack(T.transform(a[:, 0], a[:, 1])))

# ---------- 원본 ----------
B = [r for r in rd("bld") if not r["is_underground"]]
for r in B: r["g"] = proj(wkb.loads(r["geometry"]))
S = rd("seg")
for r in S: r["g"] = proj(wkb.loads(r["geometry"]))
LU = rd("landuse")
for r in LU: r["g"] = proj(wkb.loads(r["geometry"]))
INF = rd("infra")
for r in INF: r["g"] = proj(wkb.loads(r["geometry"]))

# ---------- 중심: 순천향대학교 서울병원 본관 ----------
main = [r for r in B if r["class"] == "hospital" and (r["names"] or {}).get("primary") == "본관"][0]
cx, cy = main["g"].centroid.x, main["g"].centroid.y
lon0, lat0 = Transformer.from_crs(5186, 4326, always_xy=True).transform(cx, cy)

# ---------- 큰길 방향 ----------
hist = np.zeros(180)
_c0, _s0 = 1.0, 0.0
for r in S:
    # 범위(반경 300 m) 안에 든 길이만 센다. 분리 차로는 절반, 연결로는 제외.
    if r["subtype"] == "road" and r["class"] in ("trunk", "primary", "secondary", "tertiary") and r["subclass"] != "link":
        g = r["g"].intersection(Point(cx, cy).buffer(300))
        ow = any(a.get("when") and a["when"].get("heading") for a in (r["access_restrictions"] or []))
        wgt = {"trunk": 2, "primary": 2, "secondary": 1.5, "tertiary": 1.2}[r["class"]] * (0.5 if ow else 1)
        for l in (g.geoms if hasattr(g, "geoms") else [g]):
            if l.geom_type != "LineString" or l.is_empty: continue
            c = np.array(l.coords)
            for a, b in zip(c[:-1], c[1:]):
                L = np.hypot(*(b - a))
                if L > 0: hist[int(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 180)] += L * wgt
k = np.exp(-0.5 * (np.arange(-12, 13) / 4.0) ** 2)
sm = np.convolve(np.concatenate([hist[-12:], hist, hist[:12]]), k, "valid")
theta = float(np.argmax(sm)) + 0.5
while theta > 45: theta -= 90        # 큰길을 가로·세로 축 중 북쪽이 위에 가까운 쪽에 맞춘다
th = math.radians(theta)
ct, st = math.cos(th), math.sin(th)
def loc(g):
    return shapely.transform(g, lambda a: np.column_stack(((a[:, 0] - cx) * ct + (a[:, 1] - cy) * st,
                                                            -(a[:, 0] - cx) * st + (a[:, 1] - cy) * ct)))
for L_ in (B, S, LU, INF):
    for r in L_: r["g"] = loc(r["g"])
RECT = box(-W / 2, -H / 2, W / 2, H / 2)
# 범위 넓히기: HANNAM_RECT="x0,y0,x1,y1"이면 그 네모(병원 본관이 원점)를 쓰고, HANNAM_HOLE이면 그 안쪽은 도로·보도 등을 만들지 않는다(이미 다듬은 지도에 덧붙일 때).
if os.environ.get("HANNAM_RECT"): RECT = box(*map(float, os.environ["HANNAM_RECT"].split(",")))
RCLIP = RECT.difference(box(*map(float, os.environ["HANNAM_HOLE"].split(",")))) if os.environ.get("HANNAM_HOLE") else RECT
north = [round(st, 4), round(ct, 4)]   # 지도 좌표에서 북쪽 단위벡터

# ---------- 참고 지도로 보정 ----------
REF = None
if len(sys.argv) > 3:
    REF = json.load(open(sys.argv[3])); RP = REF["georef"]; RW, RH = REF["size"]
    from PIL import Image
    ROADM = np.array(Image.open(sys.argv[3].replace(".json", "_road.png")).convert("L")) > 127
    def ref_px(x, y):
        S_, cx_, cy_, rot = RP; e, n = x * ct - y * st, x * st + y * ct      # 지도 좌표 → 동·북 → 화소
        c, s_ = math.cos(rot), math.sin(rot); e, n = e * c - n * s_, e * s_ + n * c
        return cx_ + e * S_, cy_ - n * S_
    def ref_loc(px, py):
        S_, cx_, cy_, rot = RP; e, n = (px - cx_) / S_, (cy_ - py) / S_
        c, s_ = math.cos(-rot), math.sin(-rot); e, n = e * c - n * s_, e * s_ + n * c
        return e * ct + n * st, -e * st + n * ct
    COVER = Polygon([ref_loc(*q) for q in ((6, 6), (RW - 6, 6), (RW - 6, RH - 6), (6, RH - 6))])
    # 참고 지도 범위 안: 기계학습 윤곽은 버리고(도로 위에 걸치는 등 부정확), OSM 건물은 그대로 둔다.
    is_osm = lambda r: r["sources"][0]["dataset"] == "OpenStreetMap"
    B = [r for r in B if is_osm(r) or not COVER.contains(r["g"].centroid)]
    keep = unary_union([r["g"].buffer(0) for r in B if r["g"].intersects(COVER)])
    nref = 0
    for i, t in enumerate(REF["b"]):
        g = Polygon(list(zip(t["p"][0::2], t["p"][1::2]))).buffer(0)
        if g.is_empty or not COVER.buffer(-3).contains(g): continue           # 화면 가장자리에서 잘린 것은 뺀다
        ov = g.intersection(keep).area / g.area
        if ov > .25: continue                                                # 이미 있는 건물
        if ov > 0:
            parts_ = [q for q in (g.difference(keep.buffer(.4)).geoms if hasattr(g.difference(keep.buffer(.4)), "geoms") else [g.difference(keep.buffer(.4))]) if q.geom_type == "Polygon"]
            if not parts_: continue
            g = max(parts_, key=lambda q: q.area)
        if g.area < 18: continue
        B.append({"g": g, "class": "commercial" if t["k"] == "c" else None, "names": None, "num_floors": None, "height": None,
                  "is_underground": False, "sources": [{"dataset": "REF"}], "id": "ref%05d" % i}); nref += 1
    print("reference: +%d buildings" % nref)

    def road_fix(g, w_total):
        """중심선 양옆으로 도로 띠를 재서 (옆으로 옮길 거리, 띠 폭)을 돌려준다. 못 재면 None, 띠가 안 보이면 'unseen'."""
        offs, wids, seen, n = [], [], 0, 0
        for d_ in np.arange(2, g.length - 2 + 1e-6, 4.0):
            p0, p1 = g.interpolate(d_ - 1), g.interpolate(d_ + 1); dx, dy = p1.x - p0.x, p1.y - p0.y; L_ = math.hypot(dx, dy)
            if L_ < 1e-6: continue
            q = g.interpolate(d_); lx, ly = -dy / L_, dx / L_; ts = np.arange(-16, 16.01, .5); row = []
            px, py = ref_px(q.x, q.y)
            if not (8 < px < RW - 8 and 8 < py < RH - 8): continue
            n += 1
            for t_ in ts:
                u, v = ref_px(q.x + lx * t_, q.y + ly * t_); row.append(0 <= int(v) < RH and 0 <= int(u) < RW and bool(ROADM[int(v), int(u)]))
            row = np.array(row); idx = np.where(row)[0]
            if not len(idx): continue
            c = idx[np.argmin(np.abs(ts[idx]))]
            if abs(ts[c]) > 5: continue
            seen += 1; a = b = c
            while a > 0 and row[a - 1]: a -= 1
            while b < len(row) - 1 and row[b + 1]: b += 1
            if a == 0 or b == len(row) - 1: continue                         # 교차로·광장처럼 끝이 안 보이는 곳
            offs.append((ts[a] + ts[b]) / 2); wids.append(ts[b] - ts[a] + .5)
        if n >= 3 and seen < .3 * n: return "unseen"
        if len(offs) < 3 or len(offs) < .35 * n: return None
        return float(np.median(offs)), float(np.median(wids))

# ---------- 층수 추정 ----------
def prior(a, cls):
    p = 1 if a < 40 else 2 if a < 80 else 3 if a < 160 else 4 if a < 320 else 5 if a < 650 else 6 if a < 1300 else 8
    if cls == "house": p = min(p, 2)
    if cls == "hospital": p = max(p, 5)
    if cls in ("apartments",): p = max(p, 5)
    if cls in ("shelter", "shed", "garage", "roof", "kiosk"): p = 1
    return p
for r in B:
    r["area"] = r["g"].area
    r["cen"] = (r["g"].centroid.x, r["g"].centroid.y)
known = []
for r in B:
    f, h = r["num_floors"], r["height"]
    if f: r["F"], r["Hh"], r["E"] = int(f), (float(h) if h else int(f) * FLOOR_H), 0
    elif h: r["F"], r["Hh"], r["E"] = max(1, round(float(h) / FLOOR_H)), float(h), 2
    else: r["E"] = 1
    if r["E"] != 1: known.append(r)
KX = np.array([k_["cen"] for k_ in known]); KA = np.array([k_["area"] for k_ in known]); KF = np.array([k_["F"] for k_ in known], float)
for r in B:
    if r["E"] != 1: continue
    d = np.hypot(KX[:, 0] - r["cen"][0], KX[:, 1] - r["cen"][1])
    w = np.exp(-d / 90.0) * np.exp(-(np.log(KA / max(r["area"], 5.0))) ** 2 / (2 * 0.7 ** 2)) * (d < 260)
    sw = float(w.sum()); p = prior(r["area"], r["class"])
    nb = float((w * KF).sum() / sw) if sw > 1e-6 else p
    Wn = min(sw, 2.0) * (0.35 if r["area"] < 150 else 1.0)   # 작은 집은 멀리 있는 아파트·병원 층수에 덜 끌리게
    f = max(1, round((p + nb * Wn) / (1 + Wn)))
    r["F"], r["Hh"] = f, f * FLOOR_H
    r["basis"] = [p, int((w > 0.05).sum()), round(nb, 1)]

# ---------- 전경 사진을 보고 고친 것: 순천향대학교 서울병원 본관 ----------
# 사진에서 본관은 2층 기단 위에 병동 8개 층(왼쪽 날개는 2개 층 더), 정면에 유리 계단탑, 현관 캐노피, 옥상 간판이 있다.
main["F"], main["Hh"], main["E"] = 10, 36.0, 3
def landmark(p, h, roads):
    """정면(진입로 쪽 긴 변)을 찾아 날개·유리탑·캐노피·간판의 자리를 정한다."""
    c = list(p.minimum_rotated_rectangle.exterior.coords)[:4]
    edges = [(c[i], c[(i + 1) % 4]) for i in range(4)]
    edges.sort(key=lambda e: -math.hypot(e[1][0] - e[0][0], e[1][1] - e[0][1]))
    cen = p.centroid
    def out_n(e):
        mx, my = (e[0][0] + e[1][0]) / 2, (e[0][1] + e[1][1]) / 2
        l = math.hypot(mx - cen.x, my - cen.y); return ((mx - cen.x) / l, (my - cen.y) / l), (mx, my)
    front = min(edges[:2], key=lambda e: roads.distance(Point(out_n(e)[1][0] + out_n(e)[0][0] * 12, out_n(e)[1][1] + out_n(e)[0][1] * 12)))
    (ox, oy), _ = out_n(front)
    a, b = front
    if (b[0] - a[0]) * oy - (b[1] - a[1]) * ox > 0: a, b = b, a      # 밖에서 볼 때 a가 왼쪽
    L = math.hypot(b[0] - a[0], b[1] - a[1]); tx, ty = (b[0] - a[0]) / L, (b[1] - a[1]) / L
    D = p.area / L; ang = math.atan2(ty, tx)
    P = lambda s_, n_: (round(a[0] + tx * s_ - ox * n_, 2), round(a[1] + ty * s_ - oy * n_, 2))   # s: 정면을 따라, n: 안쪽으로
    wl = 0.36 * L; wh = 7.2
    wing = affinity.translate(affinity.rotate(box(-wl / 2 + .5, -(D - 2.5) / 2, wl / 2 - .5, (D - 2.5) / 2), ang, use_radians=True, origin=(0, 0)), *P(wl / 2, D / 2 + .75))
    ex = [["box", *P(wl / 2, D / 2 + .75), round(wl - 1, 2), round(D - 2.5, 2), h, wh, round(ang, 4), 7, 4],          # 높은 왼쪽 날개
          ["box", *P(wl / 2, D / 2 + .75), round(wl - .4, 2), round(D - 1.9, 2), h + wh, .35, round(ang, 4), 6, 4],
          ["box", *P(wl + 3.5, .7), 7.0, 4.6, 0, h + 4.0, round(ang, 4), 14, 2],                                    # 유리 계단탑
          ["box", *P(wl + 3.5, .7), 7.4, 5.0, h + 4.0, .3, round(ang, 4), 6, 2],
          ["box", *P(.70 * L, -4.7), round(.5 * L, 2), 9.0, 4.9, .55, round(ang, 4), 6, 2]]                          # 현관 캐노피
    for k in range(6): ex.append(["box", *P(.47 * L + k * (.46 * L / 5), -8.4), .6, .6, 0, 4.9, round(ang, 4), 7, 2])
    s0, s1 = 1.6, wl - 1.6
    ex.append(["sign", *P(s0, 1.9), *P(s1, 1.9), h + wh + .35, 3.4])                                              # 옥상 간판 (왼쪽 → 오른쪽)
    return ex, wing

# ---------- 건물 ----------
def ring(c):  # 닫는 점 제거
    c = [(round(x, 2), round(y, 2)) for x, y in c]
    if c[0] == c[-1]: c = c[:-1]
    o = [c[0]]
    for p in c[1:]:
        if p != o[-1]: o.append(p)
    return o
def tri(poly):
    rings = [ring(poly.exterior.coords)] + [ring(i.coords) for i in poly.interiors]
    rings = [r_ for r_ in rings if len(r_) >= 3]
    v = np.array([p for r_ in rings for p in r_], dtype=np.float64)
    ends = np.cumsum([len(r_) for r_ in rings]).astype(np.uint32)
    idx = earcut.triangulate_float64(v, ends)
    return [round(float(x), 2) for x in v.flatten()], [int(i) for i in idx], [[c for p in r_ for c in p] for r_ in rings]
def polys(g, amin=0.5):
    if g.is_empty: return []
    gs = g.geoms if hasattr(g, "geoms") else [g]
    return [shapely.geometry.polygon.orient(p) for p in gs if p.geom_type == "Polygon" and p.area > amin]

def roof_items(poly, inner, floors, cls, rng):
    """옥탑 계단실, 물탱크, 실외기 — [종류, x, y, 폭, 깊이, 높이, 각도]"""
    items = []
    if inner.is_empty or floors < 2: return items
    mrr = poly.minimum_rotated_rectangle
    c = list(mrr.exterior.coords)
    e0 = (c[1][0] - c[0][0], c[1][1] - c[0][1]); e1 = (c[2][0] - c[1][0], c[2][1] - c[1][1])
    if math.hypot(*e0) < math.hypot(*e1): e0, e1 = e1, e0
    ang = math.atan2(e0[1], e0[0])
    def fits(x, y, w, d, pad=0.25):
        b = affinity.translate(affinity.rotate(box(-w / 2 - pad, -d / 2 - pad, w / 2 + pad, d / 2 + pad), ang, use_radians=True, origin=(0, 0)), x, y)
        return inner.contains(b) and all(not b.intersects(o) for o in placed)
    placed = []
    def put(kind, w, d, h, tries=40, near=None, rad=None):
        minx, miny, maxx, maxy = inner.bounds
        for _ in range(tries):
            if near: x, y = near[0] + rng.uniform(-rad, rad), near[1] + rng.uniform(-rad, rad)
            else: x, y = rng.uniform(minx, maxx), rng.uniform(miny, maxy)
            if fits(x, y, w, d):
                placed.append(affinity.translate(affinity.rotate(box(-w / 2, -d / 2, w / 2, d / 2), ang, use_radians=True, origin=(0, 0)), x, y))
                items.append([kind, round(x, 2), round(y, 2), w, d, h, round(ang, 3)]); return (x, y)
        return None
    a = poly.area
    st_ = None
    if floors >= 3 and a > 70 or (floors >= 2 and a > 110 and rng.random() < 0.6):
        n = 1 + (a > 900) + (a > 2200)
        for _ in range(n):
            w = rng.choice([3.0, 3.4, 4.0]) + (1.5 if a > 600 else 0); d = rng.choice([2.6, 3.0]) + (1.0 if a > 600 else 0)
            p = put(0, w, d, round(rng.uniform(2.6, 3.2) + (0.8 if a > 600 else 0), 1))
            st_ = st_ or p
    if floors >= 3 and a > 90 and rng.random() < (0.75 if floors >= 4 else 0.45):
        r_ = rng.choice([0.9, 1.1, 1.3])
        put(1, 2 * r_, 2 * r_, round(rng.uniform(1.8, 2.4), 1), near=st_, rad=6.0) if st_ else put(1, 2 * r_, 2 * r_, 2.0)
    if a > 45 and cls not in ("shelter", "shed", "roof"):
        n = rng.randint(1, 3) if a < 200 else rng.randint(3, 7) if a < 900 else rng.randint(6, 12)
        row = None; ux, uy = math.cos(ang), math.sin(ang)
        for i in range(n):
            if row and rng.random() < 0.75:
                x, y = row[0] + ux * 1.25, row[1] + uy * 1.25
                if fits(x, y, 0.9, 0.5, 0.05):
                    placed.append(Point(x, y).buffer(0.5)); items.append([2, round(x, 2), round(y, 2), 0.9, 0.5, 0.75, round(ang, 3)]); row = (x, y); continue
            row = put(2, 0.9, 0.5, 0.75, tries=25)
    return items

rng = random.Random(20261201)
LOOP = unary_union([r_["g"] for r_ in S if r_["subtype"] == "road" and r_["class"] in ("service", "tertiary")])
bout, est_list = [], []
for r in B:
    g = r["g"]
    if not g.intersects(RECT): continue
    if not g.is_valid: g = g.buffer(0)
    g = g.intersection(RECT).simplify(0.25)
    name = (r["names"] or {}).get("primary")
    parts = polys(g, 6.0)
    if not parts: continue
    bi = len(est_list)
    for p in parts:
        h = round(r["Hh"], 1)
        ph = 0.0; inner = Polygon()
        if p.area > 28:
            inner = p.buffer(-0.3, join_style=2)
            ph = 1.1 if r["F"] >= 5 else 0.9 if r["F"] >= 3 else 0.5
        ent = {"h": h, "f": r["F"], "e": r["E"], "ph": ph}
        if name: ent["n"] = name
        if r["class"]: ent["c"] = r["class"]
        if r["class"] == "hospital": ent["st"] = 1     # 붉은 띠 입면
        ip = polys(inner, 4.0)
        if ip:
            ent["p"] = tri(p)[2]
            ent["deck"] = [dict(zip("vi", tri(q)[:2])) for q in ip]
            ent["inr"] = [rr for q in ip for rr in tri(q)[2]]
            ent["top"] = [dict(zip("vi", tri(q)[:2])) for q in polys(p.difference(unary_union(ip)), 0.05)]
            keep = unary_union(ip).buffer(-0.35)
            if r is main:
                ent["ex"], wing = landmark(p, h, LOOP)
                keep = keep.difference(wing.buffer(1.0))
            ent["o"] = roof_items(p, keep, r["F"], r["class"], rng)
        else:
            v, i, rings = tri(p); ent["p"] = rings; ent["deck"] = [{"v": v, "i": i}]; ent["ph"] = 0.0
        c = p.representative_point(); ent["x"] = [round(c.x, 1), round(c.y, 1)]
        ent["a"] = round(r["area"])
        if r["E"]:
            ent["k"] = len(est_list)
        bout.append(ent)
    if r["E"]:
        c = parts[0].representative_point()
        est_list.append({"id": r["id"][:8], "n": name or "", "c": r["class"] or "", "a": round(r["area"]), "f": r["F"], "h": round(r["Hh"], 1),
                         "e": r["E"], "b": r.get("basis"), "x": [round(c.x, 1), round(c.y, 1)],
                         "src": {"OpenStreetMap": "OSM", "REF": "REF"}.get(r["sources"][0]["dataset"], "ML")})
allb = unary_union([Polygon(e["p"][0][i:i + 2] for i in range(0, len(e["p"][0]), 2)) if False else
                    Polygon(list(zip(e["p"][0][0::2], e["p"][0][1::2]))) for e in bout]).buffer(0)

# ---------- 도로 ----------
WID = {"motorway": 24, "trunk": 16, "primary": 20, "secondary": 13, "tertiary": 9, "unclassified": 7, "residential": 5.5,
       "living_street": 4.5, "service": 3.6, "pedestrian": 4.0, "footway": 2.0, "path": 1.6, "steps": 2.2, "cycleway": 2.0}
SIDE = {"motorway": 0, "trunk": 3, "primary": 4, "secondary": 3, "tertiary": 2.2, "unclassified": 1.5}
FOOT = ("footway", "path", "steps", "cycleway", "pedestrian")
CLIP = RECT.buffer(40)
cars, foots, rails, lanes, xw_lines = [], [], [], [], []
nfix = 0
for r in S:
    g = r["g"]
    if not g.intersects(CLIP): continue
    flags = [v for f in (r["road_flags"] or []) for v in f["values"] if f["between"] is None]
    if "is_tunnel" in flags: continue
    if r["subtype"] == "rail":
        rails.append(g); continue
    if r["subtype"] != "road" or r["class"] not in WID: continue
    cls = r["class"]
    oneway = any(a.get("when") and a["when"].get("heading") for a in (r["access_restrictions"] or []))
    link = r["subclass"] == "link"
    w = WID[cls]
    wr = r["width_rules"]
    if wr and wr[0]["value"]: w = float(wr[0]["value"])
    elif link: w = 6.5 if cls in ("primary", "trunk") else 5.0
    elif oneway and cls in ("primary", "secondary", "trunk"): w = w * 0.55
    if r["subclass"] == "parking_aisle": w = 3.0
    if cls in FOOT:
        if r["subclass"] == "crosswalk": xw_lines.append(g)
        else: foots.append((g, w, cls))
        continue
    sw = SIDE.get(cls, 0) * (0.7 if link else 1)
    g0 = g
    if REF and cls not in ("trunk", "primary") and not link:
        fx = road_fix(g, w + 2 * sw)
        if fx == "unseen": w, sw = min(w, 3.0), 0                 # 참고 지도에 길이 안 그려진 골목
        elif fx:
            off, tot = fx; nfix += 1
            if abs(off) > .6:
                try:
                    g2 = g.offset_curve(off)
                    if g2.geom_type == "LineString" and not g2.is_empty: g = g2
                except Exception: pass
            if sw > 0: sw = min(sw, max(1.5, tot * .16)); w = max(4.0, tot - 2 * sw)
            else: w = min(max(3.0, tot), 9.0)
    cars.append((g, w, sw, cls, oneway, link))

road = unary_union([g.buffer(w / 2, cap_style=1, join_style=1) for g, w, *_ in cars])
walk = unary_union([g.buffer(w / 2 + sw, cap_style=1, join_style=1) for g, w, sw, *_ in cars if sw > 0]) if cars else Polygon()
footp = unary_union([g.buffer(w / 2, cap_style=2) for g, w, c in foots]) if foots else Polygon()
bbuf = allb.buffer(0.15)
road_c = road.intersection(RCLIP).difference(bbuf).buffer(0)
walk_c = walk.difference(road.buffer(0.01)).intersection(RCLIP).difference(bbuf).buffer(0)
foot_c = footp.difference(road.buffer(0.3)).difference(walk).intersection(RCLIP).difference(bbuf).buffer(0)

def pack(g, amin=1.5, simp=0.12):
    o = []
    for p in polys(g.simplify(simp), amin):
        v, i, rings = tri(p); o.append({"v": v, "i": i, "r": rings})
    return o

# 차선: 중앙선과 차선 경계 (교차로 안쪽은 지운다)
junc = []
big = [(g, w) for g, w, sw, cls, ow, link in cars if cls in ("trunk", "primary", "secondary", "tertiary")]
EP = [(pt, w) for g, w in big for pt in (g.coords[0], g.coords[-1])]
def near_ends(pt):          # 같은 교차로에 모인 끝점들의 폭 (보정으로 끝점이 조금 어긋나도 묶이게 9 m 안)
    return [w for q, w in EP if math.hypot(q[0] - pt[0], q[1] - pt[1]) < 9]
for pt, w in EP:
    ws = near_ends(pt)
    if len(ws) >= 3: junc.append(Point(pt).buffer(max(ws) * 0.75))
junc = unary_union(junc) if junc else Polygon()
def lines_of(g):
    if g.is_empty: return []
    gs = g.geoms if hasattr(g, "geoms") else [g]
    return [[round(c, 2) for p in l.coords for c in p] for l in gs if l.geom_type == "LineString" and l.length > 2.0]
for g, w, sw, cls, ow, link in cars:
    if cls not in ("trunk", "primary", "secondary", "tertiary", "unclassified") or link: continue
    n = max(1, round(w / 3.25))
    if n < 2: continue
    lw = w / n
    for k_ in range(1, n):
        off = -w / 2 + k_ * lw
        center = (not ow) and (n % 2 == 0) and k_ == n // 2
        try: l = g.offset_curve(off) if abs(off) > 0.01 else g
        except Exception: continue
        l = l.intersection(RCLIP).difference(junc)
        for pts in lines_of(l): lanes.append({"t": 1 if center else 0, "p": pts})

# 횡단보도: 원본의 횡단 구간 + 횡단 지점
xw = []
carlines = [(g, w) for g, w, sw, cls, ow, link in cars if w >= 5]
def add_xw(pt, hint=None):
    best = min(carlines, key=lambda c: c[0].distance(pt))
    g, w = best
    if g.distance(pt) > 9 or not RCLIP.contains(pt): return
    s = g.project(pt); a = g.interpolate(max(0, s - 1)); b = g.interpolate(min(g.length, s + 1))
    dx, dy = b.x - a.x, b.y - a.y; L = math.hypot(dx, dy)
    if L < 1e-6: return
    q = g.interpolate(s)
    for o in xw:
        if math.hypot(o[0] - q.x, o[1] - q.y) < 5: return
    xw.append([round(q.x, 2), round(q.y, 2), round(dx / L, 3), round(dy / L, 3), round(w, 1)])
for l in xw_lines:
    for g, w in carlines:
        ip = l.intersection(g)
        if not ip.is_empty:
            for p in (ip.geoms if hasattr(ip, "geoms") else [ip]):
                if p.geom_type == "Point": add_xw(p)
for r in INF:
    if r["class"] == "crossing" and r["g"].geom_type == "Point": add_xw(r["g"])
nx = len(xw)
for g, w in big:
    for end in (0, 1):
        pt = g.coords[0] if end == 0 else g.coords[-1]
        ws = near_ends(pt)
        if len(ws) >= 3 and g.length > max(ws) * 2 + 8:
            d_ = max(ws) * 0.75 + 2.5
            add_xw(g.interpolate(d_ if end == 0 else g.length - d_))
# 폭이 다른 분리 차로가 나란하면 같은 횡단보도가 두 줄로 생긴다 → 그대로 둔다(각 차로를 건넌다)

# 계단 표시선
steps = [pts for g, w, c in foots if c == "steps" for pts in lines_of(g.intersection(RCLIP))]

# 녹지
green = unary_union([r["g"].buffer(0) for r in LU if r["class"] in ("park", "grass", "garden", "pitch", "playground", "forest", "meadow", "recreation_ground") and r["g"].geom_type in ("Polygon", "MultiPolygon")] or [Polygon()])
green_c = green.intersection(RCLIP).difference(bbuf).difference(road.buffer(0.2)).difference(walk).difference(footp).buffer(0)

rail_c = [pts for g in rails for pts in lines_of(g.intersection(RCLIP))]

data = {
    "meta": {"release": "2026-11-18.0", "lat": round(lat0, 6), "lon": round(lon0, 6), "theta": round(theta, 2), "north": north, "w": W, "h": H,
             "floorH": FLOOR_H, "nb": len(bout), "nKnown": sum(1 for e in bout if e["e"] == 0),
             "nEst": sum(1 for e in est_list if e["e"] == 1), "nConv": sum(1 for e in est_list if e["e"] == 2), "nPhoto": sum(1 for e in est_list if e["e"] == 3), "nRail": len(rail_c), "nRef": sum(1 for e in est_list if e["src"] == "REF"), "nRoadFix": nfix, "nXwData": nx, "nXwGen": len(xw) - nx},
    "b": bout, "est": est_list,
    "road": pack(road_c), "walk": pack(walk_c), "foot": pack(foot_c), "green": pack(green_c, 6),
    "lanes": lanes, "xw": xw, "steps": steps, "rail": rail_c,
}
json.dump(data, open(out, "w"), ensure_ascii=False, separators=(",", ":"))
json.dump({"cl": [[[round(c, 2) for q in g.coords for c in q], w, cls] for g, w, sw, cls, ow, link in cars]}, open(out + ".aux.json", "w"))
print(json.dumps(data["meta"], ensure_ascii=False))
print("size", os.path.getsize(out), "est", len(est_list), "lanes", len(lanes), "xw", len(xw), "items", sum(len(e.get("o", [])) for e in bout))
if False: print("floors dist", sorted({e["f"]: sum(1 for x in bout if x["f"] == e["f"]) for e in bout}.items()))
