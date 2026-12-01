"""template.html + data.json → 한 파일짜리 HTML
사용: python3 build.py <data.json> <출력.html>"""
import sys, os
here = os.path.dirname(os.path.abspath(__file__))
data = open(sys.argv[1], encoding="utf-8").read().replace("</", "<\\/")
html = open(os.path.join(here, "template.html"), encoding="utf-8").read().replace("__DATA__", data)
open(sys.argv[2], "w", encoding="utf-8").write(html)
print(sys.argv[2], len(html) // 1024, "KB")
