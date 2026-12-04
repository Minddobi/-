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
# 휴대폰: 16:9 무대에 가두지 않고 지도를 화면 전체에 깐다(지도가 휴대폰용 배치로 뜬다). 표지는 비율을 지키되 남는 자리를 종이색으로 채운다.
if "/* phone-fill */" not in h:
    h = rep(h, "@keyframes scIn{", "body.ph #hnBox{position:fixed!important;inset:0;z-index:-1}body.ph #hnBox iframe{width:100%!important;height:100%!important}"
            "body.ph #hnBox.show{z-index:95;animation:scIn 1.1s cubic-bezier(.2,.7,.2,1) both}body.ph #wrap{background:#f4d2a3}body.ph #stage{box-shadow:none}body.ph #rot{display:none!important}\n@keyframes scIn{")
    h = rep(h, "function hnSync(){const box=document.getElementById('hnBox'),", "/* phone-fill */const PH=matchMedia('(pointer:coarse)').matches&&Math.min(screen.width,screen.height)<600;"
            "if(PH){document.body.classList.add('ph');document.body.appendChild(document.getElementById('hnBox'))}\nfunction hnSync(){const box=document.getElementById('hnBox'),")
    h = rep(h, "document.getElementById('s39').classList.toggle('pre',S[cur].id==='sCover');", "document.getElementById('s39').classList.toggle('pre',S[cur].id==='sCover');box.classList.toggle('show',S[cur].id==='s39');")
if "/* tall-cover */" not in h:                              # 세로로 든 휴대폰: 표지를 높이에 맞춰 꽉 채우고, 제목 두루마리 → 서울병원 표시로 천천히 옮겨 간다
    h = rep(h, "function fit(){const s=Math.min(innerWidth/1600,innerHeight/900);document.getElementById('stage').style.transform=`scale(${s})`}",
            "/* tall-cover */let panC=-1;function fit(){const st=document.getElementById('stage'),ph=matchMedia('(pointer:coarse)').matches&&Math.min(screen.width,screen.height)<600;"
            "if(ph&&innerHeight>innerWidth){const s=innerHeight/900,w=innerWidth/s,c1=Math.max(800,1575-w/2),c0=Math.max(w/2+15,Math.min(c1,650));"
            "if(panC<0){panC=c1;setTimeout(()=>{st.style.transition='transform 1.9s cubic-bezier(.45,0,.2,1)';panC=c0;fit()},3300)}"
            "st.style.transform=`translateX(${(800-panC)*s}px) scale(${s})`}"
            "else{const s=Math.min(innerWidth/1600,innerHeight/900);st.style.transform=`scale(${s})`}}")
open(out, "w", encoding="utf8").write(h)
print("wrapped", len(b) // 1024, "KB →", out)
