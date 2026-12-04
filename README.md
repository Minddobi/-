# 한남동 액소노메트릭 지도

순천향대학교 서울병원 본관을 가운데 둔 가로 500 m × 세로 350 m를 WebGL2로 그린 한 파일짜리 지도.
`hannam-axonometric.html`을 브라우저에서 열면 된다(외부 요청 없음).

## 조작

| 조작 | 동작 |
| --- | --- |
| 드래그 | 이동 |
| Shift + 드래그 | 회전 · 기울기 |
| Ctrl + 휠 (트랙패드 핀치) | 확대 |
| 시각 슬라이더 · 날짜 | 그날 그 시각의 해 위치로 그림자 계산, 밤에는 창에 불 |
| 도면 보기 | 건물만 검게 칠한 평면 |
| 분해 보기 | 지반 · 도로 · 건물 몸통 · 지붕 · 옥상 시설을 위로 띄움 |
| 추정 건물 목록 | 층수를 추정한 건물 표, 지붕 빗금 표시 |
| 식당 목록 · 핀 | 종류별 핀과 상호, 누르면 병원 본관 앞에서 걸어가는 길과 가게 정보 |

처음 열면 해 질 녘 → 밤 → 아침 → 한낮(13시)으로 하루가 흐르는 동안 병원으로 줌인했다가 한 바퀴 돌면서 줌아웃하고(8초), 길이 잘 보이는 방향에 멈춘 뒤 식당 핀이 나온다.
이 장면은 열 때마다 나오고(가게 링크로 열 때는 건너뜀), 제목을 누르면 다시 볼 수 있다. 화면을 만지면 바로 멈춘다.

화면 구성(식당 안내용으로 정리한 것):

- 메뉴바: 제목, "식당 목록" (QR 보기는 가게 정보의 네이버 지도 보기 옆)(https://minddobi.github.io/-/ 의 QR 코드).
- 오른쪽 둥근 단추: 내 위치(지도 범위 안이면 거기서 출발하는 길로 바뀜), 낮/밤.
- 가게를 고르면 주소 끝에 `#가게이름`이 붙는다. 그 주소로 열면 처음 장면 없이 바로 그 가게 길안내가 열린다.
- 시각 슬라이더, 날짜, 조작 안내, 건물 툴팁, 도면 보기 · 분해 보기 등 예전 단추는 숨겼다.

## 다시 만들기

```sh
pip install pyarrow shapely pyproj numpy mapbox_earcut pillow scipy scikit-image
python3 tools/fetch_overture.py raw/                              # Overture Maps 2026-11-18.0 (S3, 익명)
python3 tools/prep_data.py raw/ data.json tools/ref/traced.json   # 투영 · 회전 · 층수 추정 · 도로 · 옥상 시설
python3 tools/build.py data.json hannam-axonometric.html
```

`tools/ref/`는 참고 지도 화면에서 읽어 온 건물 윤곽과 도로 띠다. 다른 화면으로 다시 만들려면:

```sh
python3 tools/prep_data.py raw/ base.json                         # 참고 없이 한 번
python3 tools/trace_reference.py <지도 캡처> base.json tools/ref/traced.json
```

## 자료와 한계

- 자료: Overture Maps 2026-11-18.0 (건물 · 교통 · 기반 테마, OpenStreetMap과 기계학습 윤곽 포함).
- 건물 352동. Overture의 OSM 건물 34동은 그대로 쓰고, 참고 지도 화면이 덮는 곳에서는 부정확한 기계학습 윤곽을 버리고
  화면에서 딴 윤곽 318동을 넣었다(좌표 맞춤 오차는 도로 기준 평균 3.5 m). 화면 밖 모서리는 Overture 그대로다.
- 층수가 원본에 있는 것은 3동뿐이다. 348동은 바닥 면적과 반경 260 m 안 층수가 알려진 건물의 가중 평균으로
  추정했고, 목록과 지붕 빗금으로 따로 표시한다.
- 차도 49개 구간은 참고 지도의 도로 띠에 맞춰 위치와 폭을 고쳤다. 화면에 길이 안 그려진 골목은 폭 3 m로 줄였다.
- 참고 지도 화면은 네이버 지도 캡처다. 거기서 딴 윤곽은 네이버의 지도 자료에서 나온 것이므로 공개 배포 전에 이용 조건을 확인해야 한다.
- 순천향대학교 서울병원 본관은 전경 사진을 보고 고쳤다: 7층(자동 추정) → 10층, 왼쪽 날개 2개 층,
  정면 유리 계단탑, 현관 캐노피, 옥상 간판. 병원 건물 입면에는 층마다 붉은 띠를 넣었다. 치수는 사진 눈대중이다.
- 범위 안에 지상 철도는 없다(가장 가까운 선로가 약 1.5 km 밖). 철도를 그리는 코드는 들어 있다.
- 지도는 범위 안에서 가장 큰 길인 한남대로 방향에 맞춰 30.5° 돌렸다.
- 파라펫 · 옥탑 계단실 · 물탱크 · 실외기, 창, 보도 폭, 차선은 원본에 없어 규칙으로 만든 것이다.
  횡단보도는 원본 6곳에 주요 교차로 13곳을 더했다. 지형 높낮이와 고가 · 터널은 반영하지 않았다.

## 식당 핀 · 길안내

지금의 `hannam-axonometric.html`은 밖에서 손본 지도(v11)를 560 m × 440 m로 넓힌 `tools/base/hannam-axonometric_v12_560x440.html`에 식당 기능을 덧붙인 것이다.
위 "다시 만들기" 절차는 그 이전 판을 만드는 것이라 지금 파일과 같지 않다.

```sh
python3 tools/build_graph.py raw/ tools/food/graph.json           # Overture 도로 → 길찾기 그래프 (이미 들어 있음)
python3 tools/add_food.py tools/base/hannam-axonometric_v12_560x440.html hannam-axonometric.html
```

- 식당은 `tools/food/places.json`에 있다. 상호와 위치는 네이버 지도 화면 캡처에서 읽었고(`px`는 캡처 화소 좌표),
  종류(`cat`)는 아이콘 모양과 상호로 붙였다. `guess: 1`은 짐작한 것이라 화면에 "추정"으로 나온다.
- 가게를 더하거나 고치려면 이 파일을 고치고 `add_food.py`를 다시 돌린다. `memo`, `hours`, `tel`을 채우면 가게 정보에 나온다.
  메뉴는 `"menus": [["이름", "가격", "설명(없어도 됨)"], …]`, 사진은 `tools/food/photos/`에 파일을 넣고 `"photo": "파일이름.jpg"`로 적는다(720px로 줄여 HTML 안에 넣는다).
  위치는 `"lat"`, `"lon"`으로 적을 수 있고, `"naver"`에 가게 링크를 넣으면 "네이버 지도 보기" 단추가 그 링크로 열린다.
- 캡처에 보이는 40곳 가운데 지도 범위(560 m × 440 m) 안에 드는 36곳이 들어간다.
- 길은 도로 중심선 그래프에서 가장 짧은 길을 찾은 것이다. 출발점은 본관 앞 승하차 진입로로 잡았다.
  횡단보도 위치와 건물 출입구는 반영하지 않는다.

## 범위 넓히기

다듬은 지도는 그대로 두고 바깥 띠만 자동 자료(Overture + 네이버 캡처 윤곽)로 채워 붙인다. 좌표 원점은 계속 병원 본관이다.

```sh
HANNAM_RECT="-250,-265,310,175" HANNAM_HOLE="-250,-175,250,175" python3 tools/prep_data.py raw/ big.json tools/ref/traced.json
python3 tools/extend_base.py tools/base/hannam-axonometric_v11.html big.json -250,-265,310,175 tools/base/hannam-axonometric_v12_560x440.html
```

- `tools/base/hannam-axonometric_v12_560x440.html`: 560 m × 440 m(오른쪽 +60 m, 아래쪽 +90 m). v11 건물 318동은 그대로, 옛 가장자리에서 잘려 있던 11동은 온전한 윤곽으로 바꿨고, 149동을 새로 붙였다.
- 새로 붙인 건물은 자료에 `"new": 1`이 있다. 벽·지붕색은 실제 색이 아니라 가까운 다듬은 건물 8동 가운데 하나의 색을 입힌 추정이고, 층수도 추정이다.
- 잘려 있던 11동 가운데 5동은 옛 건물과 겹쳐서 다듬어 둔 층수·색을 물려받았다(`"new": 2`).
- 이 파일을 다듬은 뒤 식당 기능을 붙일 때는 길 그래프도 같은 범위로 다시 만든다: `HANNAM_RECT="-250,-265,310,175" python3 tools/build_graph.py raw/ tools/food/graph.json`

## 공개 파일을 만드는 순서

`hannam-axonometric.html`은 표지(두루마리 장면)와 지도 두 장으로 된 파일이고, 지도는 그 안에 품겨 있다. 지도는 두 지역(병원 근처, 이태원역 근처)을 한 파일에 넣고 위쪽 메뉴로 바꿔 본다. 지도를 고치면 차례로 돌린다.

```sh
python3 tools/add_food.py tools/base/hannam-axonometric_v13_560x520.html tmp/map-h.html    # 병원 근처
HANNAM_PLACES=food/itaewon/places.json HANNAM_GRAPH=food/itaewon/graph.json \
  python3 tools/add_food.py tools/base/itaewon_v1_455x685.html tmp/map-i.html              # 이태원역 근처
python3 tools/combine.py tmp/map-h.html tmp/map-i.html hannam-map.html                     # 두 지역을 한 파일로
python3 tools/wrap.py hannam-map-all.html hannam-axonometric.html                          # 표지 파일 안에는 합친 지도를 넣는다
```

이태원역 근처 지도(455 × 685 m, 병원에서 북서쪽 가게까지)의 바탕은 이렇게 만들었다. 좌표 원점은 같은 병원 본관이고, 새 범위에 든 다듬은 건물은 그대로, 나머지는 자동 자료다.

```sh
R="-320,-75,135,610"
HANNAM_RECT="$R" python3 tools/prep_data.py raw/ it.json tools/ref/traced.json
python3 tools/new_area.py tools/base/hannam-axonometric_v13_560x520.html it.json $R tools/base/itaewon_v1_455x685.html
HANNAM_RECT="$R" python3 tools/build_graph.py raw/ tools/food/itaewon/graph.json
```

두 지역을 나누지 않고 한 장에 담은 지도(630 × 955 m, 가게 33곳)는 `hannam-map-all.html`이다.

```sh
R="-320,-345,310,610"
HANNAM_RECT="$R" HANNAM_HOLE="-250,-175,250,175" python3 tools/prep_data.py raw/ all.json tools/ref/traced.json
python3 tools/extend_base.py tools/base/hannam-axonometric_v11.html all.json $R tools/base/hannam-all_v1_630x955.html
HANNAM_RECT="$R" python3 tools/build_graph.py raw/ tools/food/all/graph.json
HANNAM_PLACES=food/all/places.json HANNAM_GRAPH=food/all/graph.json python3 tools/add_food.py tools/base/hannam-all_v1_630x955.html hannam-map-all.html
```

`hannam-map.html`은 표지 없이 지도만 여는 파일이다.
