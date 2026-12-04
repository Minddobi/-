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
AUTO = GO + "\n/* auto-next */(function(){if(S[cur].id!=='sCover')return;setTimeout(function(){if(S[cur].id==='sCover'){bEnd=0;next()}},Math.max(0,bEnd-performance.now())+200)})();"
if "/* auto-next */" not in h: assert h.count(GO) == 1; h = h.replace(GO, AUTO)
# 표지에서 지도로 끊김 없이: 지도를 표지가 뜰 때 미리 읽어 두고(보이지 않는 동안은 멈춰 둔다), 넘어가는 순간 지도의 처음 장면을 시작한다.
# 넘어간 뒤에 읽기 시작하면 그동안 화면이 멈춘 것처럼 보인다.
def rep(s, x, y):
    assert s.count(x) == 1, (s.count(x), x[:60]); return s.replace(x, y)
if "/* preload */" not in h:
    # 미리 읽은 지도는 숨기지 않고 표지 바로 밑에 깔아 둔다. 숨겼다가 보이게 하면 그 순간 그림을 다시 올리느라 멈출 수 있다.
    h = rep(h, "on=S[cur].id==='s39';", "on=S[cur].id==='s39'||S[cur].id==='sCover';/* preload */document.getElementById('s39').classList.toggle('pre',S[cur].id==='sCover');")
    h = rep(h, "@keyframes scIn{", "#s39.pre{visibility:visible!important;opacity:1!important;z-index:0!important}\n@keyframes scIn{")
    h = rep(h, "f.onload=()=>{try{", "f.onload=()=>{try{if(S[cur].id==='sCover')f.contentWindow.__map.stopIntro()}catch(_){}try{")
    h = rep(h, "if(S[cur].id!=='sCover')return;go(cur+1);", "if(S[cur].id!=='sCover')return;go(cur+1);try{document.querySelector('#hnBox iframe').contentWindow.__map.startIntro()}catch(_){}")
open(out, "w", encoding="utf8").write(h)
print("wrapped", len(b) // 1024, "KB →", out)
