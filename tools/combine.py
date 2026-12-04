"""두 지역 지도를 한 파일로 합친다. 스크립트는 같고 자료(data, food-data)만 다르므로, 둘째 지역의 자료를 따로 넣어 두고 고른 지역의 것을 읽게 한다.
사용: python3 tools/combine.py <병원 근처.html> <이태원역 근처.html> <출력.html>
지역을 바꾸면 고른 값을 적어 두고 새로 읽는다(지도 전체를 다시 짓는 것이 가장 단순하고 확실하다)."""
import sys, re, json
a, b, out = sys.argv[1], sys.argv[2], sys.argv[3]
h = open(a, encoding="utf8").read(); h2 = open(b, encoding="utf8").read()
def block(s, i):
    m = re.search(r'<script id="%s" type="application/json">(.*?)</script>' % i, s, re.S); assert m, i; return m
names = [p["n"] for p in json.loads(block(h2, "food-data").group(1))["places"]]
add = "".join('\n<script id="%s-i" type="application/json">%s</script>' % (i, block(h2, i).group(1)) for i in ("data", "food-data"))
e = block(h, "food-data").end(); h = h[:e] + add + h[e:]
def rep(s, x, y):
    assert s.count(x) == 1, (s.count(x), x); return s.replace(x, y)
h = rep(h, "JSON.parse(document.getElementById('data').textContent)", "JSON.parse(document.getElementById(window.__AREA === 'i' ? 'data-i' : 'data').textContent)")
h = rep(h, "JSON.parse($('food-data').textContent)", "JSON.parse($(window.__AREA === 'i' ? 'food-data-i' : 'food-data').textContent)")
HEAD = """<script>
(() => { // 지역: h = 병원 근처, i = 이태원역 근처. 창 이름과 sessionStorage에 적어 두어 새로 읽어도 남는다.
  const I = %s; let a = '', deep = ''; try { deep = decodeURIComponent(location.hash.slice(1)); } catch (e) {}
  if (I.includes(deep)) a = 'i'; else if (deep) a = 'h'; else if (/^hn-area-[hi]$/.test(window.name)) a = window.name.slice(8); else try { a = sessionStorage.getItem('hn-area') || ''; } catch (e) {}
  window.__AREA = a === 'i' ? 'i' : 'h';
  window.__setArea = v => { if (v === window.__AREA) return; window.name = 'hn-area-' + v; try { sessionStorage.setItem('hn-area', v); } catch (e) {}
    try { if (location.hash) history.replaceState(null, '', location.pathname + location.search); } catch (e) {} location.reload(); };
})();
</script>
""" % json.dumps(names, ensure_ascii=False)
h = rep(h, "</head>", HEAD + "</head>")
open(out, "w", encoding="utf8").write(h); print(out, len(h) // 1024, "KB", "| 둘째 지역 가게:", names)
