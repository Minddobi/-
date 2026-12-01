"""Overture Maps(2026-11-18.0)에서 한남동 일대 원본을 받아 parquet으로 저장한다.
사용: python3 fetch_overture.py <출력 폴더>
"""
import sys, os
import pyarrow.dataset as ds, pyarrow.fs as fs, pyarrow.parquet as pq

RELEASE = "overturemaps-us-west-2/release/2026-11-18.0"
BOX = (126.995, 37.527, 127.016, 37.541)  # xmin, ymin, xmax, ymax
LAYERS = {
    "bld": "theme=buildings/type=building",
    "seg": "theme=transportation/type=segment",
    "landuse": "theme=base/type=land_use",
    "infra": "theme=base/type=infrastructure",
}

def main(out):
    os.makedirs(out, exist_ok=True)
    s3 = fs.S3FileSystem(anonymous=True, region="us-west-2")
    f = ((ds.field("bbox", "xmin") > BOX[0]) & (ds.field("bbox", "xmax") < BOX[2])
         & (ds.field("bbox", "ymin") > BOX[1]) & (ds.field("bbox", "ymax") < BOX[3]))
    for name, path in LAYERS.items():
        d = ds.dataset(f"{RELEASE}/{path}/", filesystem=s3, format="parquet")
        t = d.to_table(filter=f)
        pq.write_table(t, os.path.join(out, name + ".parquet"))
        print(name, t.num_rows)

if __name__ == "__main__":
    main(sys.argv[1])
