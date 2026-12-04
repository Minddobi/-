"""지도 한 장(hannam-map.html)을 표지 · 두루마리 장면이 있는 공개 파일(hannam-axonometric.html) 안에 넣는다.
사용: python3 tools/wrap.py hannam-map.html hannam-axonometric.html
공개 파일은 지도를 base64로 <script id="hnSrc">에 품고 있다가 지도 장에 들어설 때 iframe으로 띄운다. 그 자리만 바꿔 끼운다."""
import sys, re, base64
src, out = sys.argv[1], sys.argv[2]
h = open(out, encoding="utf8").read()
m = re.search(r'(<script type="text/plain" id="hnSrc">)(.*?)(</script>)', h, re.S); assert m, "hnSrc 자리가 없다"
b = base64.b64encode(open(src, "rb").read()).decode()
open(out, "w", encoding="utf8").write(h[:m.start(2)] + b + h[m.end(2):])
print("wrapped", len(b) // 1024, "KB →", out)
