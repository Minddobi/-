"""지도 한 장(hannam-map.html)을 표지 · 두루마리 장면이 있는 공개 파일(hannam-axonometric.html) 안에 넣는다.
사용: python3 tools/wrap.py hannam-map.html hannam-axonometric.html
공개 파일은 지도를 base64로 <script id="hnSrc">에 품고 있다가 지도 장에 들어설 때 iframe으로 띄운다. 그 자리만 바꿔 끼운다."""
import sys, re, base64
src, out = sys.argv[1], sys.argv[2]
h = open(out, encoding="utf8").read()
m = re.search(r'(<script type="text/plain" id="hnSrc">)(.*?)(</script>)', h, re.S); assert m, "hnSrc 자리가 없다"
b = base64.b64encode(open(src, "rb").read()).decode()
h = h[:m.start(2)] + b + h[m.end(2):]
# 표지가 다 그려지면 누르지 않아도 지도로 넘어간다(처음 열었을 때 한 번만. 되돌아가서 보는 표지는 그대로 머문다)
GO = "go((parseInt(location.hash.slice(1))||1)-1);"
AUTO = GO + "\n/* auto-next */(function(){if(S[cur].id!=='sCover')return;setTimeout(function(){if(S[cur].id==='sCover'){bEnd=0;next()}},Math.max(0,bEnd-performance.now())+1500)})();"
if "/* auto-next */" not in h: assert h.count(GO) == 1; h = h.replace(GO, AUTO)
open(out, "w", encoding="utf8").write(h)
print("wrapped", len(b) // 1024, "KB →", out)
