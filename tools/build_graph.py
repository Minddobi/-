"""Overture 도로 구간 → 걸어서 길찾기용 그래프(지도 좌표). 사용: python3 build_graph.py <parquet 폴더> <graph.json>"""
import sys, os, json, math
import numpy as np, pyarrow.parquet as pq, shapely
from shapely import wkb
from shapely.geometry import Point, box
from shapely.ops import substring
from pyproj import Transformer
src, out = sys.argv[1], sys.argv[2]
T = Transformer.from_crs(4326, 5186, always_xy=True)
proj = lambda g: shapely.transform(g, lambda a: np.column_stack(T.transform(a[:, 0], a[:, 1])))
B = pq.read_table(os.path.join(src, "bld.parquet")).to_pylist()
main = [r for r in B if r["class"] == "hospital" and (r["names"] or {}).get("primary") == "본관"][0]
c0 = proj(wkb.loads(main["geometry"])).centroid; cx, cy = c0.x, c0.y
th = math.radians(30.5); ct, st = math.cos(th), math.sin(th)          # prep_data.py와 같은 회전
loc = lambda g: shapely.transform(g, lambda a: np.column_stack(((a[:, 0] - cx) * ct + (a[:, 1] - cy) * st, -(a[:, 0] - cx) * st + (a[:, 1] - cy) * ct)))
AREA = box(*map(float, os.environ.get("HANNAM_RECT", "-250,-175,250,175").split(","))).buffer(25)   # 넓힌 지도는 HANNAM_RECT="x0,y0,x1,y1"
nodes, nid, edges, names = [], {}, [], []
def node(key, p):
    if key not in nid: nid[key] = len(nodes); nodes.append([round(p.x, 1), round(p.y, 1)])
    return nid[key]
for r in pq.read_table(os.path.join(src, "seg.parquet")).to_pylist():
    if r["subtype"] != "road" or r["class"] in ("motorway", "trunk") or not r["connectors"]: continue
    if any("is_tunnel" in f["values"] and f["between"] is None for f in (r["road_flags"] or [])): continue
    g = loc(proj(wkb.loads(r["geometry"])))
    if not g.intersects(AREA): continue
    nm = (r["names"] or {}).get("primary") or ""
    if nm not in names: names.append(nm)
    cs = sorted(r["connectors"], key=lambda c: c["at"])
    for a, b in zip(cs[:-1], cs[1:]):
        if b["at"] - a["at"] < 1e-9: continue
        s = substring(g, a["at"], b["at"], normalized=True)
        if s.geom_type != "LineString" or s.length < .2 or not s.intersects(AREA): continue
        pts = list(s.coords)
        edges.append([node(a["connector_id"], Point(pts[0])), node(b["connector_id"], Point(pts[-1])), names.index(nm),
                      1 if r["class"] == "steps" else 0, [round(v, 1) for p in pts for v in p]])
json.dump({"n": nodes, "e": edges, "names": names}, open(out, "w"), ensure_ascii=False, separators=(",", ":"))
print("nodes", len(nodes), "edges", len(edges), "names", len(names), os.path.getsize(out) // 1024, "KB")
