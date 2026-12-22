# 바뀐 점

Equion의 판별 변경 기록. 새것이 위에 있습니다. 설계 결정은 [`docs/DECISIONS.md`](docs/DECISIONS.md)(D-번호), 검증은
[`docs/explain/validation.md`](docs/explain/validation.md), 계획은 [`docs/ROADMAP.md`](docs/ROADMAP.md).

## 다음 판 (아직 내지 않음 — 0.13.0)

값을 표로 읽고 고치기, 차트의 모양 정하기, 객체가 그때와 달라졌는지 견주는 지문(D77). Lectern Studio 의 값 격자 · 차트 고치기 · 보고서 잇기가 이것을 쓴다.
화면을 설명하는 문서와 안내의 말은 Lectern Studio 의 분석 공간에 맞췄다.

> 모양을 정한 그래프가 든 `.equion` 은 **형식 판 3** 으로 저장한다 — 0.12 이하의 equion 은 그 파일을 열지 않는다. 그런 그래프가 없는 파일은 전과 같다.

### 새 기능
- **값 고치기** `equion 파일.equion edit CP=812.3@2019Q4 "Y=1900 1912.5@2019Q3" G=0@2020Q1:2020Q4` — 칸 여럿을 한 번에, 한 일은 한 줄. 하나라도 틀리면
  아무것도 고치지 않고 틀린 칸을 짚는다. `--extend` 로 파일 끝 다음 기간을, `--new` 로 새 시리즈를. 풀이 결과는 고치지 못한다. 이 고침으로 낡은 결과를 알린다.
- **차트의 모양** `equion 파일.equion graph g_y Y CP R --transform yoy --set "R=right level" --line "2008Q4=위기" --forecast 2020Q1` — 모양(선 · 막대 ·
  쌓은 막대 · 영역 · 점), 값(수준 · 로그 · 차분 · 전기 대비 · 전년 대비 · 지수), 왼쪽과 오른쪽 축의 제목 · 범위 · 로그 눈금, 기준선, 전망 구간, 범례 자리.
  시리즈 없이 치면 준 것만 고치고 `auto` 는 자동으로 되돌린다. 그리는 구간에 값이 없는 시리즈나 구간 밖의 기준선 · 전망은 보이지 않는다고 알린다. 라이브러리는 `wf.graph(…, look={…})`. 색은 전처럼 Lectern 에서 고른다.
- **되돌리기** `equion 파일.equion undo` · `redo` — 마지막으로 고친 명령부터 하나씩, 누가 한 일이든. 파일은 그 일을 하기 전의 내용이 되고 고친 차례는 하나 올라간다.
  equion 명령 밖에서 바뀐 파일은 되돌리지 않는다. 앞 내용은 이 PC 의 사용자 폴더(`%LOCALAPPDATA%\equion\undo`)에 파일마다 50번 · 30일 · 200MB 까지 두고
  오래된 것부터 지운다. `EQUION_UNDO=0` 이면 두지 않는다. 작업 프로세스에는 요청 `undo` · `redo` 와 `objects` 의 `undo` · `redo` · `undo_why`, `history` 의 `undone`.
- **진행과 멈춤** — 작업 프로세스 규약 판 3. 모형 풀이 · 전망 · 확률적 모의 · 요인으로 나누기 · FIML 이 어디까지 왔는지 알리고, 요청 `cancel` 로
  멈춘다. 멈추면 파일은 그대로이고 작업 프로세스는 계속 쓴다. 판 1 · 2 의 화면에는 전처럼 요청마다 한 줄만 간다. 계산한 값은 달라지지 않는다.
- **보고서에 옮길 때의 자료 줄** `equion 파일.equion show eq_c --cite` — 모든 파일 동작에. 차트까지 넣고 표·차트마다 `자료: 나라.equion · eq_c · 고친 차례 4` 와
  출처의 주석을 단다. 화면의 '문서로 보내기' 와 같은 꼴이라, Claude 가 터미널에서 옮긴 표도 분석이 바뀌면 Lectern Studio 가 '낡음' 으로 알린다.
- **풀이 결과 다시 보기** `equion 파일.equion solution 모형 [--scenario 이름]` — 다시 풀지 않고 solve · forecast 와 같은 표를. 객체 화면의 '보기' 에도.
- **작업 프로세스**(규약 판은 2 그대로): 요청 `values`(값 격자 — 반올림하지 않은 수, 고칠 수 있는지와 까닭, 다음 기간), `objects` 의 항목마다 지문 `digest`(같으면 그
  객체의 보기도 같다), `line` 의 `readonly`(파일을 고치는 줄이면 하지 않고 denied), `run` · `line` 응답의 `view`(같은 표를 다시 볼 보기 명령), 틀린 칸의 자리
  `cells`. 화면 낱말 명령 `grid` — 모르는 화면에는 폼. 폼 `graph` 가 그 자리의
  차트를 미리보기로 준다(features `preview-chart` · `row-fields`). `values` 의 `unknown` 은 없는 이름으로 새 시리즈를 만들 수 있는지와 까닭.
- 할 일 표에 '값 고치기'(시리즈 하나 · 여럿 · 그룹 · 파일 전체), '풀이 결과'(모형 · 시나리오), '차트 고치기'(그래프), '그래프로 저장'(시리즈 하나도).

### 바뀐 것
- 화면에 나오는 말: 'Equion 파일' → '작업 파일'(시작 화면 · 새 파일 폼 · 맡기기 요청 글), 차트 자리의 한 줄은 '차트는 Lectern Studio 에서 보입니다', `guide docs` 의 묶음 이름은
  '화면 설명'. 명령 · 선택지 · 요청의 이름은 그대로다.
- Windows 설치 파일의 'Lectern 에 등록' 은 기본으로 끈다 — Lectern 0.131~0.137 의 Equion 탭에만 필요하다. Lectern Studio 에는 equion 이 함께 들어 있다.
- `graph` 가 같은 이름의 다른 객체(식 · 모형 …)를 덮지 않는다 — 이름을 다르게 하라는 오류. 막대 그래프는 `show` 에서도 막대로 그린다(전에는 선).
- 그래프 객체의 범례는 아래에, 시리즈를 적은 차례로 놓는다(전에는 오른쪽에 이름순). 0.12.0 의 그래프를 보고서로 보냈으면 Lectern Studio 가 그 차트를 한 번
  '낡음' 으로 알린다 — 다시 보내면 된다.

### 고친 것
- **월 자료의 차트에서 가로축의 달이 1 · 10 · 11 · 12 · 2월 차례로 놓이던 것** — 자료의 차례대로 놓는다(0.10.0 부터의 결함. 값은 맞았지만 선이 엇갈렸다).
  자기상관의 시차와 히스토그램의 계급도 같다. 분기·연 자료의 차트는 그대로다.
- 본 판이 낡았는지를 파일의 자물쇠 안에서 다시 본다 — 보고 나서 고치기까지의 짧은 틈에 다른 쪽이 고쳐도 conflict 로 알린다.
- `an var · vecm · ecm … --keep` 이 계산에 쓴 임시 객체(an_var 와 그 식들)를 파일에 남기던 것 — 메모만 남긴다.

### 문서
- 명령 줄의 키를 Lectern 0.137(그 저장소의 D255)이 정한 대로 — `/` 로 줄에 가기 · Enter 는 친 줄을 하기 · Ctrl+Space 로 제안 목록 · 줄 안의 F1. Lectern 에서 — 탭과 화면, 사용설명서 5.8절.
- 객체 목록 · 오른쪽 메뉴 · 객체 화면 · 명령 줄이 Lectern 0.137.0 부터 보인다고 적었다(소개 페이지 · 개발 계획).
- Lectern 0.138.0 부터 Equion 화면이 Lectern Studio 의 분석 공간으로 옮겨 간 것을 소개 페이지 · 설치 안내 · README 에 적었다.
- 화면 설명 열 쪽 · 따라하기 네 장 · 사용설명서 · 작업 안내 · 스킬을 Lectern Studio 의 자리 이름으로 다시 썼다 — 분석 공간 · 작업 파일 창 · 객체 창 · 할 일 메뉴 · 출력 기록.
  '작업 파일과 창'(1쪽)과 '보고서로 보내기'(9쪽)는 새로 썼고, 값 고치기 · 차트 고치기 · 되돌리기의 절을 더했다. 따라하기 1에 '차트를 만들어 보고서로', 2에 '값을 고치고 되돌리기'.
- `installer/lectern_check.py` 가 Lectern 의 새 점검 셋(객체 · 명령 줄 · 사람 시나리오)도 돌리고, 분석 공간이 Lectern Studio 로 옮겨 간 저장소(0.138 부터)에서는 그 점검을 돌린다.

## 0.12.0 — 2026-12-22

객체 중심과 빠른 실행 줄(D76) — 고른 것으로 할 일을 equion 이 정하고, 같은 표가 메뉴 · 오른쪽 메뉴 · 객체 화면 · Claude 의 명령에 쓰인다.
Lectern 은 이번 판에 그대로다(옛 화면은 새 요청을 쓰지 않는다). 객체 목록 · 여럿 고르기 · 오른쪽 메뉴 · 객체 화면 · 메인 화면 맨 아래의 명령 줄은
그것을 그릴 줄 아는 다음 Lectern 에서 보인다.

### 새 기능
- **할 수 있는 일 표**(`equion/cli/objects.py`): 고른 것(파일 · 시리즈 하나 · 여럿 · 그룹 · 식 · 식 여럿 · 모형 · 시나리오 · 그 밖의 객체)과 수(하나 · 둘 · 여럿)에
  맞는 '보기' 와 '할 일' — 할 일마다 파일 동작 하나와 폼의 처음 값. 파일 동작 `verbs 이름…` 이 같은 표를 명령과 함께 보인다(Claude 가 사람이 본 메뉴를 고르게).
- **작업 프로세스의 새 요청**(규약 판은 2 그대로, hello 의 `ops` 로): `objects`(사이드바의 객체 목록 — 묶음 · 아이콘 · 한 줄 설명 · 낡음 · 접기) ·
  `verbs`(오른쪽 메뉴) · `line`(빠른 실행 줄 — `dry` 로 미리보기, `?` 로 도움말) · `complete` · `history` · 화면 `screen` 의 `object`(머리 · 보기 · 할 일 · 첫 보기). 화면 낱말에
  `objects` · `multi` · `verbs` · `object-screen` · `quickline`, 명령 `object`, 아이콘 `series` · `group` · `scenario`. hello 에 빠른 실행 줄의 안내 글(`quick` — 제안 · 기록을 받는지도).
- **빠른 실행 줄**(`equion/cli/quick.py` — Lectern 의 Equion 메인 화면 맨 아래, 화면 너비의 명령 줄): `equion 파일.equion` 뒤에 칠 명령 그대로 + 줄이기 셋 — `이름 = 식`(genr) · `ls·tsls·nls·gmm·liml·wls 이름 식`(est,
  이름을 빼면 `eq_목표변수`) · 따옴표 없이 친 마지막 식 · 글. 친 줄은 한 일에 읽은 명령으로 남는다. 다른 프로그램의 명령 문법은 받지 않는다(D13).
- **명령 줄의 제안 · 설명 · 기록**: 요청 `complete`(지금 치는 낱말에 맞는 동작 · 시리즈 · 그룹 · 식 · 모형 · 시나리오 · 함수 · 선택지 · 고를 값 · 기간 · 파일, 커서 뒤의 흐린 글자 — 앞서 친 줄이 이어지면 그 줄의 나머지, 지금 동작의 꼴과 지금 칠 칸) · `history`(파일의 한 일로 된 명령 기록 — 누가 · 언제 · 결과) · `? est` · `granger ?` 로 동작 · 분석 하나의 설명서. 같은 파일은 다시 읽지 않아(바뀐 때 · 크기로) 칠 때마다 불러도 수 ms.
- **새 파일 동작 아홉**: `group`(그룹 객체 — 구성원은 식도, 분석 · 값 보기 · 식 추정에서 구성원으로 펴짐) · `seas`(STL · 고전 분해 — 이름_SA · 이름_SF) ·
  `disagg`(낮은 주기 파일의 시리즈를 Denton · Chow-Lin · 보간으로 나눔, 구간은 저절로) · `wald` · `omitted` · `redundant`(계수 검정) ·
  `eqview`(실측 · 적합 · 잔차 · 재귀 계수 · 시차 분포) · `system`(SUR · 3SLS · FIML · OLS · 2SLS — 시스템 객체) · `fcsteval`(RMSE · MAE · Theil U · Diebold-Mariano).
- **시나리오의 경로**: `scenario --override 변수=값|식|시리즈[@처음[:끝]]` · `--addfactor 식=값@…` · `--control 목표=수단:경로시리즈`.
- **값 보기의 식**: `series` 가 식(`dlog(Y)`)과 그룹을 받고, 둘~여덟 개면 흐름 차트.
- **분석 고르기 칸**: 갈래 차례(자료 살펴보기 → 기초 통계 → 단위근 · 공적분 → 인과 · 동학 → 식 → 모형), 고르기의 설명에 갈래.

### 형식
- **.equion 형식 판 2**: 그룹 객체(`{"type": "group", "name", "members"}`). 그룹이 든 파일만 판 2 로 쓰고 나머지는 판 1 그대로 — 0.11 이하의 equion 은 판 2 를
  '새 판' 이라며 열지 않는다(그룹을 지우면 다시 판 1). 모양 정의 `equion.schema.json` 도 판 1 · 2.

### 고친 것
- 설치 파일 시험(`installer/smoke.py`)이 같은 앱 ID 로 깔고 지우면서 그 PC 에 이미 깔린 equion 의 제거 항목(Windows '설치된 앱')까지 지우던 것 — 먼저 적어 두고 되돌린다.

### 문서
- 사용설명서 5절(새 동작 · 할 수 있는 일 · 빠른 실행 줄) · 7절, Lectern 에서 — 탭과 화면(객체 목록 · 오른쪽 메뉴 · 객체 화면 · 빠른 실행 줄) · 자료(그룹 · 계절조정 ·
  나누기) · 식 추정(계수 검정 · 식 보기 · 시스템) · 모형(외생 경로 · 조정항 · 목표 맞추기 · 예측 평가) · 분석. 규약 4.1절. Lectern 세션에 넘길 글 `docs/LECTERN_OBJECTS.md`.

## 0.11.1 — 2026-12-21

Lectern 0.135.0(그 저장소의 D253)과 함께 — 설명과 AI 도구 안내도 equion 이 내주고 Lectern 은 끼우기만 한다(D75).

### 새 기능
- **Lectern 사용설명서의 Equion 장**: 화면 중심의 설명 열 쪽(`docs/lectern/` — 탭과 화면 · 새 파일 · 자료 · 식 추정과 진단 · 모형 · 풀이 · 시나리오 · 전망 ·
  분석 · 메모 · 한 일 · 함께 쓰기 · Claude 와 함께 · 문서로 보내기와 보고서 · 문제가 생겼을 때)을 함께 설치한다. Lectern 0.135 는 equion 이 등록되어 있으면
  이 쪽들을 사용설명서(F1)의 8장 'Equion' 아래에, 따라하기를 그 장과 예제 가이드에 끼운다. 쪽마다 '같은 일을 터미널에서'.
- **따라하기를 화면 중심으로**: 네 장의 차례마다 Equion 탭에서 누를 곳(**화면에서**)을 명령 블록 앞에 — 명령과 출력은 그대로.
- **설명서의 묶음**: 요청 `docs` 와 `eqn.help.docs()` 의 문서마다 `group`(chapter · guide · manual), 차례는 Lectern 에서 → 따라하기 → 사용설명서.
  `equion guide docs` 목록에 묶음 열.
- **스킬을 Lectern 의 AI 도구 설정으로**: 등록 파일에 스킬 폴더(`skill`) — Lectern 0.135 의 설정 › AI 도구에 'Equion 스킬' 줄이 생겨 상태(없음 · 같음 · 다름)를
  보이고 모두 맞추기로 넣는다(Claude Code · Codex · Antigravity · OpenCode). `equion lectern status` 에 스킬 폴더와 Claude Code 스킬의 상태.
- **스킬은 짧은 길잡이**: 판마다 바뀌는 명령 표 · 문법 예를 빼고, 설치된 판의 `equion guide` 를 읽게 한다. 스킬 글에 표(`<!-- equion:skill 해시 -->`)를 달아
  `equion guide skill --install` 은 equion 이 쓴 스킬(옛 판 포함)을 `--force` 없이 새 판으로 바꾸고, 손으로 고친 스킬은 그대로 둔다.
- **식 추정의 가중치**: 파일 동작 `est --weights 식`(화면의 `--weights` 칸) — 주면 wls(가중 최소제곱). wls 에 가중치가 없거나 다른 추정법에 가중치를 주면
  까닭을 알린다(전에는 wls 를 고르면 내부 오류).

### 고친 것
- **설치본의 파이프 출력 인코딩**: Windows 설치본의 실행기는 Python 을 격리 모드(-I)로 띄워 `PYTHONIOENCODING` 을 읽지 않는데, equion 은 그 값이 있으면
  사람이 인코딩을 정한 것으로 보고 파이프 출력을 시스템 코드 페이지(cp949)로 두었다 — UTF-8 로 읽는 쪽(Claude Code 의 셸 · 등록이 부르는 `guide skill --path`)에서
  한글이 깨졌다. 격리 모드에서는 정하지 않은 것으로 보고 UTF-8 로 쓴다 (한글 · 공백이 든 설치 경로의 등록에 스킬 자리가 빠지던 것).

### 문서
- 사용설명서 7절 — Lectern 사용설명서의 Equion 장 · AI 도구의 Equion 스킬. 규약 — docs 의 group, 등록 파일의 칸(8절). Claude 용 안내 — 화면을 물으면
  `equion guide docs lectern-…` 를 가리킨다.

## 0.11.0 — 2026-12-21

Lectern 0.134.0(그 저장소의 D252)과 함께 — 그 뒤로는 equion을 올려도 Lectern은 대부분 그대로다.

### 새 기능
- **화면을 자료로 — 작업 프로세스 규약 판 2**(D74): 시작 화면 · 폼의 칸 · 미리보기 · 알림 · 'Claude 에게 맡기기'의 글 · 개요의 아이콘과 머리 한 줄을
  equion이 보내고, Lectern은 정한 화면 낱말(블록 · 칸 · 명령 · 기능 · 아이콘 — `equion/cli/ui.py`)로 그리기만 한다. 요청 `screen` · `form`이 늘고,
  `run`은 폼의 값(`values`)을 그대로 받는다. 화면이 알리지 않은 낱말은 쓰지 않는다(대체 낱말로). 판 1 도 그대로 말한다 — Lectern 0.131~0.133과 함께 써도 된다.
- **새 파일 세 걸음**(Lectern의 Equion 탭): ① 무엇으로 시작할까요(예제로 연습 · 내 자료 파일로 · 빈 파일로) ② 고른 것만(예제 카드 · 프로젝트의 엑셀 · CSV 목록 ·
  주기 단추와 그 주기의 처음 값) ③ 미리보기 · 이름 · 둘 곳 · 제목. 이름은 자료에서 저절로(예제는 따라하기와 같은 나라 · 월 · 연, 자료 파일은 그 이름,
  빈 파일은 모형, 겹치면 -2), 같은 이름 · 폴더 밖 · 주기와 맞지 않는 기간은 그 칸에 까닭. 읽지 못하는 표는 미리보기에 까닭과 'Claude 에게 맡기기'.
  파일이 하나도 없으면 '예제로 바로 시작' — 묻지 않고 나라.equion을 만들어 열고 따라하기 1을 열 단추를 보인다.
- `equion new`의 이름을 뺄 수 있다 — `equion new --example macro_q` → 나라.equion(같은 규칙).

### 문서
- 규약(`docs/reference/protocol.md`) — 판 2(화면 낱말 · screen · form · 대체 낱말 · 판 맞추기). 사용설명서 4.1 · 7절 — 이름 없이 만들기, 새 파일 세 걸음.

## 0.10.1 — 2026-12-21

### 새 기능
- **설명서를 함께 설치**(D73): 사용설명서(`docs/manual`)와 따라하기 네 장(`docs/follow`)이 패키지 안(`equion/help/docs/`)에 든다 — 원본은 저장소의
  `docs/` 하나이고 휠을 만들 때 넣는다. 문서 사이의 링크는 묶음 안의 이름으로, 묶음 밖의 문서는 GitHub의 같은 판 주소로 바꿔 보인다.
  - Lectern(0.133.0 이상)의 Equion 화면 머리에 '설명서' — 이 문서들을 Lectern의 설명서 창처럼 따로 창에 띄운다(인터넷 없이, 설치한 판 그대로).
  - 명령줄 `equion guide docs`(목록) · `equion guide docs 문서`(그 문서 md) · `--path`(문서 폴더). Python에서는 `eqn.help.docs()` · `eqn.help.doc_text(이름)`.
  - 작업 프로세스(규약 판 1 그대로)에 요청 `docs`, hello 응답에 받는 요청 목록 `ops` — 화면은 `ops`에 있는 요청만 쓴다.
- samiblog.cloud/equion/ — 릴리스를 발행하면 소개 · 내려받기 페이지가 저절로 다시 만들어진다(D72).

### 문서
- 사용설명서 7절 — '설명서' 단추, Lectern 원격 모드(0.132.0부터 원격 터미널을 켠 때만 Equion 탭). 규약(`docs/reference/protocol.md`)에 docs · ops.

## 0.10.0 — 2026-12-20

방향을 바꿨다(D68~D70, 2026-12-20): 인터페이스는 명령줄(주로 AI와의 대화로)과 Lectern 추가 기능(Equion 탭) 둘, 작업 단위는 `.equion` 파일 하나.
계획은 [`docs/LECTERN.md`](docs/LECTERN.md). Lectern 쪽은 Lectern 0.131.0(그 저장소의 D249)과 함께 쓴다.

### 새 기능
- **`.equion` 파일**(D69): 한 분석(자료 · 식과 추정 결과 · 모형 · 시나리오 · 풀이 결과 · 그래프 · 표 · 메모 · 한 일)을 JSON 글 파일 하나에.
  같은 내용이면 같은 글자(열쇠 차례 고정 · 시리즈 하나는 한 줄 · 큰 숫자는 끝), 실수는 가장 짧은 표기라 저장 · 열기를 거쳐도 계산이 비트까지 같다.
  추정 · 풀이 결과에 입력의 지문을 붙여 손으로 고치거나 자료가 바뀌면 낡은 결과로 알린다(`equion.workfile.eqfile.stale`). 저장은 숨은 자물쇠
  (`.<이름>.equion.lock`)와 고친 차례(`revision`)로 다른 쪽(Lectern · Claude · 터미널)의 고침을 덮지 않는다(`ConflictError` — `force=True`면 덮어씀).
  형식의 정의는 JSON Schema(`equion/workfile/equion.schema.json`)와 [파일 형식](docs/reference/formats.md).
- **메모 객체** `wf.text(이름, md)` — Markdown 글 하나를 워크파일에(`TextObject`).
- `equion check 파일.equion` — 형식과 낡은 결과(`--strict`면 낡은 결과도 3, `--json`). `equion info 파일.equion`.
- **파일 명령 `equion 파일.equion 동작 …`**(D68 F2): 보기(`show` · `series` · `log` · `check`) · 자료(`import` · `genr` · `smpl` · `meta` · `delete`) ·
  추정(`est` — `@inst`면 2SLS) · 모형(`model` · `scenario` 충격 `G=+10%@2015Q1:2019Q4` · `solve` · `forecast`) · 메모(`memo` · `graph` · `title`) ·
  분석(`an` — 등록부의 분석 가운데 시리즈 · 식 · 모형 · 식 객체가 대상인 것, `--keep 이름`이면 결과를 메모로). 결과는 Lectern 문서 모양의 md(`--json` · `--charts`).
  고치는 동작은 자물쇠 안에서 읽기 → 고치기 → 한 일 한 줄 → 쓰기 — 한 일은 `log --script`로 그대로 다시 돌릴 명령 줄이 된다. 동작은
  `equion.workfile.actions`에 등록되고(`run_action` · `catalog`) 명령줄 · Lectern 작업 프로세스 · Claude용 안내가 함께 쓴다.
- `equion new 파일.equion [--data 자료 | --freq Q --start … --end …] [--title] [--force]` — 새 파일. `equion snapshot 파일.equion -p 폴더 [--model …]` —
  프로젝트 폴더의 지금 상태(자료 회차 · 모형)를 파일 하나로.
- Claude용 안내(`equion guide`)와 스킬이 파일 중심 — 2절 '`.equion` 파일로 일하기'(동작 표는 등록에서 자동), 보고 꼴에 파일의 예.
- **예제 자료 '가상 나라'**(D71): `macro_q`(분기 1980Q1~2024Q4) · `macro_m`(월 1995M1~2024M12, 계절조정 전 지표 포함) · `macro_a`(연 1960~2024).
  미국 연방 정부 기관의 공개 통계를 단위를 바꾸고 작은 잡음을 더해 만든 가상 자료 — 흐름 · 위기 · 계절성은 실제와 닮았고 숫자는 다르다. 세 주기가
  서로 맞고(월 → 분기 → 연 평균) 국민소득 항등식이 맞는다. 출처는 `THIRD-PARTY-NOTICES.md`, 만드는 코드 `equion/datasets/_make_macro.py`.
- `equion new 파일.equion --example 이름` — 예제 자료(설명 · 단위 포함)로 새 파일.
- **작업 프로세스 `equion serve --stdio 폴더`**(D70 F3): Lectern의 Equion 탭이 띄워 두고 JSON 한 줄씩 주고받는 규약 판 1 — 요청 여덟 가지
  (`hello` · `list` · `outline` · `catalog` · `view` · `run` · `new` · `check`)와 `bye`. 경로는 폴더 안의 상대 경로만(밖 · 숨김 · 드라이브 ·
  `\\서버` 경로 · 폴더 밖을 가리키는 링크는 거절), 동작은 파일 명령의 등록 그대로, Python 단계는 돌리지 않는다. `run`에 폼을 채운 때의 고친 차례를
  주면 그사이 터미널이 고친 파일에는 아무것도 하지 않고 `conflict`로 알린다. 규약은 [작업 프로세스 규약](docs/reference/protocol.md).
- **Lectern에 등록 `equion lectern install · status · uninstall`**(D70 F5): Lectern 설정 폴더(`%APPDATA%\\Lectern\\addons\\equion.json`)에
  이 equion 실행 파일의 전체 경로 · 판 · 규약 판을 적는다 — Lectern(0.131 이상)을 다시 켜면 사이드바에 Equion 탭이 생기고 그 탭이 이 실행 파일을
  작업 프로세스로 띄운다. 등록 전에 `--version`으로 equion인지 본다(아니면 3). `status`는 등록한 판 · 규약 판이 이 equion과 맞는지.
- **Windows 설치 파일**(`installer/` — `build.py`로 만들고 `smoke.py`로 시험): Python 런타임까지 묶은 사용자별 설치(관리자 권한 없음).
  `bin\\equion.exe` 하나를 PATH에 넣고(PowerShell · cmd · Git Bash) Lectern에 등록한다(고르는 칸). 제거하면 PATH와 그 설치의 등록을 지운다.
- `equion lectern install`은 equion.exe가 없는 곳에서 `python -m equion`으로 돌면 `python.exe`와 정해진 인자 `-I -m equion`을 등록한다.
  `equion lectern uninstall --if-under 폴더` — 등록한 실행 파일이 그 폴더 안의 것일 때만 지운다.
- 작업 프로세스의 `catalog`에 예제 자료 목록(`examples` — Lectern의 새 파일 폼)과 인자마다 화면에 보일 이름(`label` — 명령줄의 metavar)이 더해졌다.
- **사용설명서**(`docs/manual/`)와 **따라하기**(`docs/follow/` — 분기 거시 모형 · 월 물가와 실업 · 연 공적분과 전망 · Claude와 대화) — 명령을 실제로 돌린 출력.
- 추정 결과 md에 실제로 쓴 표본(결측 · 시차로 줄어든 뒤 — 전: 정한 구간이나 '처음~끝')과 강건 표준오차(`HAC(시차 4)` 등)를 적는다(`--json`의 `sample` · `cov`).
- `forecast(…, exog_fill="growth")`에서 0 · 음수가 있어 증가율로 늘릴 수 없는 외생변수(통계 불일치처럼)는 마지막 값으로 채우고 결과의
  `fill_fallback`에 남긴다(전: 전망 전체가 오류). 파일 명령 `forecast`는 그 사실을 결과에 적는다.

### 바뀜
- **`wf.save("이름")`의 기본이 `.equion` 파일**이다(전: `이름.eqw/` 폴더). `.eqw`로 끝나는 경로를 주면 전처럼 폴더로 쓴다. `eqn.wfopen("이름")`은
  `이름.equion` · `이름.eqw/`를 차례로 찾는다. 옛 `.eqw/` · `.mmw/` · `.wt/`는 계속 읽는다. `wf.save(…, force=False)` 인자가 더해졌다.
- `equion convert 옛것 새이름`의 결과가 `.equion` 파일이다(전: `.eqw/` — `.eqw`로 끝나는 새이름을 주면 그대로). 있는 파일 · 폴더는 덮지 않는다(3).
- 방정식 객체에 `inputs`(추정할 때 입력의 지문), 모델 객체에 `_solved`(시나리오마다 푼 기록과 지문)가 있다 — 옛 `.eqw/`에도 함께 쓴다.
- md의 상관 색 격자(`vega_heat`)가 색 조합과 글자 색을 적지 않는다 — Lectern이 사람이 고른 색 조합으로 그린다. md 차트 도우미
  (`vega_line` · `vega_bar` · `vega_heat` · `vega_scatter`)는 CSV 이름 대신 행 목록을 받으면 자료를 차트 안(`values`)에 넣는다.
- 분석 'VAR'의 결과 줄 'Granger 5% 유의'가 p값 행렬을 읽지 못해 늘 '없음'이던 것을 고쳤다(전: 유의한 쌍이 있어도 '없음').
- 파일 명령의 분석 결과 md: 두 층 열의 표(VAR 계수)는 식마다 표 하나로 나누고, 뜻 없는 번호 색인(0, 1, 2 …)은 보이지 않는다.
- 문서 도구(`build_docs.py`)가 출력에 코드 울타리(```)가 들면 더 긴 울타리(````)로 싼다.
- 파일 명령의 `scenario --help`가 도움말 속 `%`(충격 `G=+10%@…`)를 서식으로 읽다 죽던 것을 고쳤다 — 동작마다 `--help`를 시험한다.
- 객체 이름 오류 글에 쓸 수 있는 글자를 적었다. 프로젝트 분석 '식 진단'의 '알아서 한 것'은 파일에서 돌 때 '파일의 식을 지금 자료로 다시 추정해 진단'.
- **Equion Desk를 그만둔다**(D68): `0.2.0rc3`에서 멈추고 정식판은 내지 않는다. 저장소에서 `desk/` 패키지(uv workspace)·Desk 사용설명서(`docs/desk/`)·
  CI의 Desk 작업 셋을 걷었다 — 코드와 설명서는 태그 `desk-v0.2.0rc3`에 있고, 기획 자료는 `docs/archive/`로 옮겼다.
- **`equion desk show`와 `Project.desk_show`를 없앴다** — 알릴 앱이 없다. 요청 파일 `work/desk/requests.jsonl`도 쓰지 않는다(옛 파일은 그대로 둬도 된다).
- 예제 프로젝트의 template 이름 `desk` → **`project`**(`equion new 폴더 --template project` · `eqn.Project.create(폴더, template="project")`). 옛 이름 `desk`도 받는다.
- 작업 기록·바뀜 기록의 '누가'에 `lectern`(Lectern의 작업 프로세스)이 더해졌다. 명령 한 줄 실행기(`equion.cli.line.run_line`)의 기본 '누가'는 `lectern`(전: `desk`).
  옛 기록의 `desk`는 그대로 읽는다.

## 0.9.1 — 2026-11-13

전체 기능을 짜지 않은 눈으로 다시 시험하고(엔진 · 프로젝트 명령 · Desk 화면 · Claude용 안내 · 사용자 문서 — D66), 이어 예측하기 어려운 상황의 시나리오(낯선 자료와 모형 · 여러 달 운영과 끊김 · 여럿이 동시에 · 거친 파일 환경 · 실제 Claude Code 왕복 — D67)로 한 번 더 시험해 찾은 것을 고친 판. Equion Desk 사용설명서(따라하기 — [`docs/desk/`](docs/desk/README.md))를 새로 썼습니다.

### 바뀜
- **출력 인코딩**: Windows에서 `equion`의 출력이 콘솔이 아닌 곳(파이프·파일 — Claude Code의 셸, 자동화, `> 파일`)으로 나가고 출력 인코딩을 정하지 않았으면(`PYTHONIOENCODING`·`PYTHONUTF8` 없음) UTF-8로 씁니다. 한국어 Windows에서 `equion guide`·`--json`이 cp949로 나가 UTF-8로 읽는 쪽에서 깨지고 `—`가 `—`로 바뀌던 것이 없어집니다(Python 3.15의 기본과 같다 — PEP 686). 콘솔 출력은 그대로이고, `PYTHONIOENCODING`으로 정한 인코딩은 그대로 따릅니다(그 인코딩에 없는 글자만 `\uXXXX`). 내보낸 Python 스크립트(`with eqn.script.session(…)`)와 노트의 Python 블록·스크립트의 `py` 단계도 같습니다.
- **손으로 고친 결과 구역**: `note run`이 손으로 고친 구역을 덮지 않고 건너뛰면 종료 코드 3입니다(다른 블록은 돌고, 글 끝에 까닭, `--json`이면 결과에 `error`). `report update`도 같습니다(`--dry-run`은 0). 스크립트(`.eqs`) 안에서는 그 단계(`note run`·`report update`·`report add --key`)가 멈추지 않고 `!`(까닭과 함께)로 남고 실행은 이어 갑니다 — 카드의 '볼 것'에 나옵니다. 전에는 `note run`이 0으로 끝나 스크립트에 ✓로 보였고, `report add --key`는 스크립트를 멈췄습니다.
- `note run`에서 노트가 부를 수 없는 줄이 있는 블록은 종료 코드 3입니다(전: 1 — `note check`·스크립트 검사와 같게). 블록의 명령이 실패하면 1 그대로.
- **상대 경로 규칙 하나**: 있는 파일을 가리키는 상대 경로는 지금 폴더에서 먼저, 없으면 프로젝트 폴더에서 찾습니다 — `check 식.txt --data …`(`-p`도 받는다)·`data add`·`data preview`·`data define --file`·`note run·check·add`·`report add·check·update`. 그래서 `-p`로 다른 폴더에서 `data add DATA/raw/inbox/x.csv --source 이름`(`data inbox`가 알려 주는 꼴)·`check EQUATIONS/demand.txt --data work/data/<회차>/series.csv`가 되고, `notes/`에서 `note check x.md`, `DATA/raw/`에서 `data preview x.csv`가 됩니다. 새로 만드는 파일의 상대 경로는 프로젝트 폴더 기준입니다 — `bundle make --out exports/x.zip`(전: 지금 폴더 기준)도 `export --xlsx`와 같게. `guide skill --install project`는 하위 폴더에서 쳐도 프로젝트 폴더의 `.claude/skills/`에 씁니다.
- 끝나지 못한 스크립트 실행(Desk의 '취소'·창 닫기·강제 종료)도 실행 기록을 남깁니다: 실행은 시작할 때 이름을 잡아 두고(`work/run/.active/<이름>.json`) 단계마다 상태를 적으며, 다음 실행이 그 이름으로 '끝나지 못함(취소·중단)' 기록(그때까지의 단계와 기록, 종료 코드 130)을 남기고 새 번호를 씁니다. 그 실행의 바뀜 기록이 가리키는 `run:` 이름이 다른 실행에 다시 쓰이지 않습니다. 이 기록은 `--replay`로 다시 하지 못합니다.
- `block add`는 자료에 없는 시리즈를 쓰는 식을 거절합니다(추정식은 목표까지, 항등식은 우변 — 항등식의 새 목표는 된다). 0.9.0 바뀐 점에 적은 대로입니다.
- `an list`는 프로젝트 밖에서도 됩니다(등록부만 본다).
- 분석 옵션의 한계를 계산 전에 옵션 이름으로 봅니다 — `an unitroot Y --lags -5` → "--lags는 0 이상이어야 합니다(받은 값 -5)"(전: "시차 -5은(는) 0~-5 사이여야 합니다"). `an split --help`에는 `--smpl`이 나오지 않습니다(받지 않는 선택지).
- 스크립트 단계에서 추정 기록의 기준이 '판단 못 함'(그 추정법이 기준의 검정을 계산하지 않음 — c(n) 식 등)이면 그 단계도 `!`와 까닭("기준 판단 못 함 demand:CN(…)")으로 표시합니다(전: ✓).
- Claude용 안내(`equion guide`·스킬 초안·예제 프로젝트의 CLAUDE.md·README)를 지금 동작에 맞췄습니다 — 정의를 고치는 명령(`block add·remove`·`data define`·`model/block/group define`·`scenario define`·`note add`)과 먼저 물을 것(`milestone restore`·`history revert`), 프로젝트 지도(`VIEWS/`·`work/milestones/`·`exports/`, 시나리오·블록 파일을 고치는 명령), `p.hs(…, record=True)`일 때만 기록, `desk show model:main`, '알아서 한 것'은 `work show`로 전부, 스크립트 단계의 '누가'(`스크립트` · `run:`), 손으로 고친 구역의 종료 코드, 상대 경로 규칙, '기준 판단 못 함'.
- `equion history revert`에 `--force`(뒤의 바뀜이 같은 곳을 고쳤어도 그 파일을 통째로 그 바뀜 앞 내용으로). 겹치면 종료 코드 3(전에는 늘 0). Python `History.revert(…, force=False)`가 겹치면 `RevertConflict`(ValueError — `.change`·`.files`).
- 전망의 시나리오 충격·식 보정의 기간 가운데 전망 구간 밖은 풀 때 뺀다(알아서 한 것에 "… 전망 구간 밖은 뺌 → 2020Q1~2020Q2") — 전에는 실측 자리(전망 앞 기간)에도 충격이 들어갔다. 통째로 밖이면 입력 오류(3).
- 기록에 새 열쇠: 추정 `smpl`(준 표본 표기, 없으면 null)·`from`(`an keep`이 낸 식이면 그 분석 기록), 전망 `vintage_pin`(`--vintage`로 묶은 회차)·`unsolved`(빈 값이 있을 때만), 판단 기준 `untested`·`note`(판단 못 함일 때만). `est --adopted`의 행에 `untested`·`note`·`mismatch`·`as_adopted`(있을 때만), `.flagged`는 판단 못 한 식도 넣는다.
- `ScenarioChange.warnings`(`scenario define --json`의 `warnings`).
- 프로젝트 폴더에 `work/.lock`(빈 파일)이 생긴다 — 고치는 명령이 잠금에 쓴다. 지워도 되고(다음 명령이 다시 만든다) 묶음·이정표에는 들어가지 않는다.
- 임시 파일·폴더 이름이 `<파일>.<pid>-<임의>.tmp-equion` · `.tmp-<이름>-<pid>-<임의>`로 바뀌었다(전: `<파일>.tmp-equion` · `.tmp-<이름>`).
- 명령이 정의 파일을 쓸 때 지금 파일이 CRLF면 CRLF로 쓴다(전에는 언제나 LF).
- 다른 프로그램이 파일을 쥐고 있거나 다른 명령이 고치는 중이어서 난 오류는 종료 코드 3(입력 오류)이다 — 전에는 대개 1(트레이스백). `--json`이면
  `{"error": {"kind": "input", …}}`. 라이브러리에서는 `equion.work.ProjectBusy`·`FileBusy`(둘 다 `ValueError`, `FileBusy`는 `PermissionError`이기도 하다).
- `equion block add`의 `--json`에 `new_block`(새로 만든 개별 식 블록 — 없으면 null)이 더해졌다.
- 노트를 실행하는 사이 노트의 블록이 바뀌었으면(다른 명령·편집기) 결과 구역을 쓰지 않고 입력 오류로 알린다(만든 기록은 남는다) — 전에는 말없이 덮었다.
- **해만 적은 구간의 끝은 그 해의 마지막 기다**(EViews의 `smpl 2000 2019`처럼): 분기 자료의 `2000:2019`는 2000Q1~2019Q4(전에는 2019Q1, n=77), 월 자료의
  `2018:2019`는 2018M1~2019M12(전에는 2019M1). 시작은 전처럼 그 해의 첫 기. 적용되는 곳 — `wf.smpl("2000", "2019")`·`wf.smpl("2000 2019")`,
  `eqn.wfcreate("q", "Q", "2020", "2021")`(8기), `wf.extend("2026")`(2026Q4까지), `fill(…, end=)`, 풀이·전망·HS·시나리오·확률 모의의 `start`·`end`
  (`m.solve("2018", "2019")`), 방정식의 `@smpl 2000 2019`, 프로젝트의 구간(`est --smpl`·`hs --range`·`[hs] range`·`[forecast] range`·시나리오의 `to`),
  `equion run --smpl`, 엔진의 `WorkTable` 표본·전망. 자료에 그 해의 일부만 있으면 자료 안에서 그 해의 첫·마지막 기다(자료가 2019Q2에서 끝나면 끝 `2019`는
  2019Q2 — 전에는 시작 `2000`이 2000Q1이 없는 자료에서 오류였다). 연간 자료와 `2019Q4` 같은 기간 표기는 그대로, 엔진 API의 정수는 전처럼 위치다.
  **하위 사용자**: 끝을 해만 적은 스크립트·설정(`smpl 2000 2019` 등)은 표본·풀이 구간이 그 해 끝까지 늘어 숫자가 달라진다 — 옛 결과를 그대로 원하면
  `2019Q1`처럼 기간으로 적는다. 기간 연산은 `data/periods.py`의 `parse_period(…, end=True)`·`locate(…, end=True)`·`resolve_span`에서 한다.
- 수렴한 해의 확인은 받아들인 해를 바꾸지 않는다 — 보통 모형의 결과는 바이트까지 그대로다(엔진·시나리오·워크파일 시험의 풀이 154회와 예제 프로젝트
  HS·전망 표 33개가 고치기 전과 최대 상대차 0). 확인 비용은 선형 블록의 자코비안 판정을 기억해 두어 풀이 시간의 몇 %다.
- 보고서의 바꿔 낄 기록 = 보고서가 다루는 회차에서 같은 계산을 다시 한 것. 보고서가 다루는 회차는 머리(첫 구역 앞)에 적힌 회차 하나(`report new`가 적는 '자료 회차 …'와 제목), 없으면 구역 기록들이 모두 같은 회차면 그 회차, 그것도 아니면 구역마다 그 기록의 회차. 새 회차의 같은 계산은 바꿔 끼지 않고 `report check`가 '새 회차에 같은 계산'으로 알리며 `report new 새이름 --from 이것`을 권한다 — `--from`은 머리의 회차를 지금 회차로 바꾸고(머리에 회차가 없으면 제목 아래 한 줄), 그 보고서의 `report update`가 지금 회차의 기록으로 바꾼다. `--to`로 고른 기록은 그대로 따른다(D66의 '같은 계산을 새 자료로 다시 한 것'을 같은 회차 안으로 좁힘).
- 선행변수: `equion.toml`의 `[forecast] mce`·`[hs] mce`(`"fair-taylor"` · `"stacked"` · `false`)와 `sim --mce`·`hs --mce`(`fair-taylor`·`stacked`·`no`), Python `p.sim(mce=…)`·`p.hs(record=True, mce=…)`. 전망은 정하지 않으면 선행변수가 있을 때 Fair-Taylor 모형 일관 기대로 풀고(끝 뒤 선행 값은 끝 값 유지) '알아서 한 것'에 적는다(기록 `mce`). 과거 재현은 정하지 않으면 선행 값에 실측(완전 예견)을 넣고 그렇다고 알린다 — `--mce`면 조립 명세에 남아 `--replay`가 그대로. 정적·fit 풀이는 MCE가 없다고 적는다. 엔진의 `mce=True` 경고는 프로젝트 명령에서 보이지 않는다.
- 자료 만들기가 지금 회차보다 짧은 자료(같은 이름의 시리즈가 시작이 늦거나 끝이 이름)를 거절한다 — `data build --allow-shorter`, Python `data_build(allow_shorter=True)`. 거절은 `equion.projects.vintage.ShorterError`(`ProjectError`의 하위). 예제 프로젝트의 자료를 이름이 같은 더 짧은 자료로 바꿀 때도 해당한다.
- 새 필드: `BuildResult.warnings` · `InboxItem.notes`(받은 파일 상태 `shorter`) · `ReportResult.notes` · `StepResult.warnings`(실행 기록 단계의 `warnings`) · sim 기록 `mce` · `data use --json`의 `warnings` · `milestone restore --json`의 `data`.
- **Claude용 안내**(`equion guide`·스킬 초안): 판단 기준에 걸린 기록(걸러짐·판단 못 함)의 채택은 사람이 이름을 대고 시켜도 까닭을 보이고 한 번 확인받는다, `milestone restore`·`history revert`는 무엇이 물려지는지(사람·Desk가 한 바뀜)를 먼저 보인다, `work clean --yes`는 미리보기를 보이고 묻는다, 후보는 3~5개부터, '무슨 일이 있었나'는 기록을 읽어 답한다, 채택 기록의 표본은 `est --adopted`가 그대로 쓴다, Windows PowerShell 5.1에서 파일은 `-Encoding utf8`로 읽는다 — 실제 Claude Code 왕복 시험(D67)에서 Claude가 이름을 댄 기준 미달 식을 묻지 않고 채택한 것이 까닭.

### 고침
- **지시자 열 이름과 같은 사용자 열**: 자료에 `TREND`·`_Q2`·`D_2008Q4`·`STEP_…` 같은 열(대소문자 무시)이 있으면 `@trend`·`@seas`·`@d`·`@step`이 그 열을
  몰래 지시자로 쓰고, `wf.extend()`가 사용자 자료를 0,1,2…로 덮어썼습니다. 이제 어느 열이 어느 지시자와 겹치는지 알리고 이름을 바꾸라는 오류로 멈춥니다
  (값이 지시자와 똑같은 열 — 지시자 열을 내보냈다 다시 연 경우 — 은 그대로 지시자로 받습니다). `wf["TREND"] = …`처럼 사용자가 쓴 지시자 열은 사용자 자료가 되어
  기간을 늘려도 다시 계산하지 않습니다.
- **열 크기가 크게 다른 회귀변수의 OLS**: 원 단위 수준(~1e14)과 % 금리를 함께 회귀하면 유사역행렬이 한 방향을 잘라 계수가 경고 없이 틀렸습니다. 잘라 낸 방향이
  있는데 열 크기를 맞추면 완전 순위일 때만 맞춘 행렬로 풉니다(OLS·WLS·TSLS·GMM·LIML, `eqn.stats.pinv_cols` — 결과의 `extra["column_scaled"]`). 그 밖의 입력은
  계산 순서가 그대로라 결과가 바이트까지 같습니다.
- **stacked MCE의 `terminal="hold"`**: 끝 다음 값이 풀린 끝 값이 아니라 첫 추정(실측)에 묶여 Fair-Taylor·독립 계산과 다른 해가 나왔습니다. 이제 Newton이 끝 값을
  바꿀 때마다 같이 바뀌고 자코비안에도 들어갑니다.
- **대문자 `@INST`**: 파서는 받는데 워크파일 API는 소문자만 찾아, `ls("… @INST …")`가 몰래 TSLS가 되고 `tsls`·`gmm`·`liml`은 도구변수가 없다며 거절했습니다.
  이제 같은 규칙(대소문자 무시)으로 알아봅니다(프로젝트 `est`·`an diag`도).
- **csv·xlsx의 숫자가 아닌 칸**: `n.a.` 같은 칸이 하나 있으면 열 전체가 글자형으로 열려 뒤의 추정·genr·검정이 칸 위치 없이 실패했습니다. 이제 그 칸만 결측으로 읽고
  어느 열·시점의 어떤 값인지 경고로 알립니다(원자료 불러오기 틀과 같은 규칙, `wfopen`·`wf.read`·엔진 `Data`). 숫자가 하나도 없는 열은 모두 결측이라고 따로 알립니다.
- **풀이 결과 별칭 시리즈**: 두 번 풀면 앞 풀이의 값이 별칭 시리즈(`Y_0`)에 남았습니다(설명은 '구간 밖은 빈 칸'). 이제 마지막 풀이만 담습니다 — `control`의 결과
  시리즈(`G_C`)도. 별칭과 이름이 같은 사용자 시리즈(직접 만든 `I_1` 등)는 덮어쓰지 않고 오류로 알립니다. 워크파일은 풀이가 쓴 시리즈 목록을 `results`에
  저장합니다(목록이 없는 옛 워크파일은 '시리즈 + 별칭' 이름으로 알아봅니다).
- **`--set` 값의 형**: 참거짓 매개변수에 `flag=maybe`가 말없이 False가 되고, 정수에 `n=abc`는 날것의 traceback · 종료 코드 1 · 틀린 안내('쓰이지 않은 --set: n')였습니다.
  이제 어느 값이 어떤 형이어야 하는지 알리는 입력 오류(종료 코드 3)입니다. 참거짓은 true·false·yes·no·on·off·1·0.
- **AR 오차식의 진단**: `serial_lm`·`white`·`reset`은 'OLS 식에만(…: OLS)'이라는 앞뒤가 맞지 않는 문구로 거절하고 `diagnostics()`는 같은 검정을 계산해 보였습니다.
  이제 둘 다 같은 기준(AR 오차가 없는 OLS) — AR 오차식의 `diagnostics()`는 잔차 검정만 하고, 거절 문구가 이유(AR 오차)를 말합니다. `serial_lm` 설명의 'OLS·WLS'도 고쳤습니다.
- **적합값(`eq.fitted`)**: 지금 자료의 실측 − 저장한 잔차라 추정 뒤 자료를 바꾸면 달라졌습니다. 이제 추정에 쓴 종속변수 − 잔차입니다(자료가 그대로면 값은 같습니다).
- **대소문자·주석**: `@TREND`·`@STEP(…)`·`Y(-1 TO -2)`도 받습니다(`@SEAS`·`@D`·`LOG`처럼). `ls("CN c Y  # 주석")` 같은 식 글자의 `#` 뒤는 방정식 파일·`append`처럼 주석입니다.
- **명령줄 종료 코드**: 식이 쓴 변수가 자료에 없으면(`ls("I c NOPE")`, genr의 없는 시리즈) `equion run`이 1(스크립트 오류) 대신 3(입력 오류)을 냅니다 — `equion check`와
  식 문법 오류와 같게. 예외는 `UnknownVariableError`(`ValueError`의 하위 — 잡는 코드는 그대로).
- **메시지**: 빈 구간(`m.solve("2012Q4", "2010Q1")`)은 위치가 아니라 기간 라벨로 알립니다(`m.forecast`도). `m.stochastic(reps=0)`·`wf.fill(window=0)`은
  numpy 문구나 틀린 안내 대신 '1 이상'이라고 알립니다. 연간 워크파일의 `wf.elem("Y", 2000)`(정수는 위치)은 해를 글자로 주라고 안내합니다.
- **되돌리기가 뒤의 바뀜까지 지우던 것**: `equion history revert h…`(Desk의 되돌리기도)가 그 바뀜 앞의 파일을 통째로 써서, 그 뒤에 같은 파일을 고친 바뀜(예: `model define mx` 뒤의 `data use`·`group define`, 채택 뒤의 `est --adopted --adopt if_pass`)이 말없이 사라졌다. 이제 **그 바뀜 하나만** 물린다 — 그 바뀜의 차이만 지금 내용에서 거꾸로 적용하고(뒤의 바뀜은 그대로, 메모에 "그 바뀜만 물림(뒤의 바뀜 …은(는) 그대로)"), 뒤의 바뀜이 같은 줄(TOML이면 같은 키)을 고쳤으면 아무것도 쓰지 않고 멈춘다(종료 코드 3 — 겹친 파일과 뒤의 바뀜 목록, 할 수 있는 것). `--force`면 전처럼 그 파일을 그 바뀜 앞 내용으로 통째로 쓴다(뒤의 바뀜도 그 파일에서 함께 물림 — 메모에 남는다). 되돌리기의 되돌리기는 그대로 된다.
- **보고서 `report update`·`report check`의 '더 새 기록'이 다른 갈래의 기록을 고르던 것**: 옛 회차에 묶어 푼 전망(`sim --vintage … --as …`), 바꿔 끼운 과거 재현(`hs --swap`), 그때 그대로 다시(`hs --replay`), 다른 식 후보(OLS 표 자리에 NLS 후보), 다른 표본(`--smpl`)이 구역을 바꿔 꼈다. 이제 '같은 계산을 새 자료로 다시 한 것'만 — 전망: 모형·시나리오·풀이 방식이 같고 다른 회차에 묶지 않은 것, 과거 재현: 모형(블록)·풀이 방식이 같고 바꿔 끼우기·다시 돌리기가 같은 것, 추정: 부품·식 글자·추정법·계수 공분산·표본 표기가 같은 것(`est --adopted`의 다시 추정), 분석: 분석·대상·옵션·표본이 같은 것.
- **항등식에 식 보정**: `scenario define … --addfactor demand:Y=5`(Y는 항등식)를 받아 두었다가 `sim`이 엔진 오류(종료 코드 1, Traceback)로 끝났다. 이제 쓰기 전에 거절하고(종료 코드 3 — "항등식에는 보정항을 붙이지 않습니다"), 손으로 쓴 시나리오 파일도 `sim`이 풀기 전에 입력 오류(3)로 알린다. 항등식이 정하는 내생변수에 준 충격도 같다. `sim`에서 엔진의 풀이 오류는 모두 입력 오류(3)로 알린다.
- **전망의 연간 표가 통째로 비던 것**: 수렴하지 않은 내생변수 하나(전망 구간이라 대신 쓸 실측이 없어 빈 값)가 연간 평균·증가율 표 전체를 비웠다. 이제 변수마다 계산한다(그 변수만 빈칸, 증가율은 바로 앞 해와). 그 경우 "실측 대체 8기"라 하지 않고 "수렴하지 않은 기간 8기 — 실측이 없어 빈 값: RL 8기"라 적고, 기록의 짧은 글에 `! 풀지 못한 값  RL 8기(…)`, 값의 종류(flags.csv)는 '결측', 기록에 `unsolved`.
- **`est --adopted`가 블록 파일과 다른 식의 채택 기록과 견주던 것**: 블록 파일의 줄을 고친 뒤에도 옛 채택 기록과 '계수 최대 변화'를 셈하고 "옛 계수 유지"라 했다(과거 재현·전망은 실제로 다시 추정한다). 이제 "채택 기록의 식이 블록 파일과 다름(계수 변화를 견주지 않음)"·"모형은 블록 파일의 식을 지금 자료로 추정해 푼다"라고 사실대로 적는다(행에 `mismatch`).
- **`--smpl`·`--cov`로 추정해 채택한 식을 `est --adopted`가 자료 전체·보통 공분산으로 다시 추정하던 것**: 이제 채택 기록과 같은 방법으로 — 표본 표기 그대로(`1990Q1:last`처럼 끝이 last면 지금 자료 끝까지 늘어난다), 계수 공분산 그대로. 행과 글에 "채택 기록대로 표본 … · 공분산 …".
- **`work clean`이 기록 번호를 다시 쓰고 아직 쓰이는 기록을 지우던 것**: 지운 뒤 새 기록이 지운 번호(cn_0001 …)를 다시 받아 보고서·노트·바뀜 기록의 이름이 다른 계산을 가리킬 수 있었다. 이제 지운 번호도 다시 쓰지 않는다(전망의 `연-월_시나리오_N`도). 정리는 자료 정의의 `made_by = "an:…"`, 파생식의 `# an:…`, 채택표의 지난 판(바뀜 기록의 사본 — 되돌리면 다시 가리킨다), 남기는 추정 기록을 낸 분석(`an keep`의 ECM·VAR …)도 지킨다.
- **검정이 없는데 '기준 통과'**: `[criteria] tests = ["lm", "reset"]`인데 TSLS·NLS·NL-TSLS 추정은 그 검정을 계산하지 않아 `"pass": true`로 통과했고 `est --adopted --adopt if_pass`가 채택했다(c(n) 식은 기대 부호도 볼 수 없는데 "(항 없음)"으로 통과). 이제 "판단 못 함: 검정 없음 — LM(2)·RESET을(를) TSLS에는 계산하지 않음"(`pass` = null, `untested`·`note`), `if_pass`는 채택하지 않고 `!`로 표시한다(`work list`에 '판단 못 함'). 검정을 다 계산한 OLS 기록은 전과 같다.
- **정의 쓰기의 빈틈**: `model define … --exclude demand:NOPE`(그 모형에 없는 식)를 쓰고 조립 때에야 알렸다 — 이제 쓰기 전에 거절(3). `view define … --range 2015Q1:zzz`처럼 풀 수 없는 구간을 저장했다 — 이제 거절(3). `scenario define`이 전망 구간 밖의 충격(효과 없음)·거꾸로인 기간을 받았다 — 이제 거절하고, 기간 일부가 밖이거나 추정식의 내생변수에 준 충격(그 식의 보정항으로 들어간다 — %가 아니라 그 수만큼)이면 `!` 알림. 값이 숫자가 아닌 시나리오 파일 하나(`value = "abc"`)가 `scenario list`를 통째로 실패시켰다("could not convert string to float") — 이제 그 파일만 파일 이름과 함께 '읽지 못함'.
- `--json`이면 표준출력이 늘 JSON 하나입니다 — `scenario define`·`block add`·`block remove`(성공·오류)의 앞에 자료를 여는 줄(`[이름] 열기 series.csv — …`)이 붙던 것. 글 출력에서도 그 줄을 감춥니다(`model·block define`·`milestone`·`bundle`·`scenario` — 다른 프로젝트 명령과 같게).
- 내보낸 Python 스크립트(`script export --py`)가 단계에서 멈추면 말없이 끝나던 것 — `.eqs` 실행처럼 멈춘 단계와 까닭(`멈춘 단계 [9] … — …`)을 표준오류에 보입니다(`python x.py`·`equion run x.py` 둘 다).
- `note check`가 기록 없는 블록(`ident`·`assemble`·`data list` 등)을 회차가 바뀐 뒤에도 '정상'이라 하던 것 — `note run --stale`과 같은 규칙(실행 때의 자료 회차·정의 파일이 지금과 같은가)으로 '낡음'을 말합니다. `note run --stale`은 낡지 않은 기록 없는 블록을 더는 다시 돌리지 않습니다.
- 거꾸로 된 구간(`hs core --range 2019Q4:2019Q1`·`ident … --range 1990Q1:1980Q1`)이 "구간이 비었습니다: 199 > 196"이던 것 — "구간의 시작(2019Q4)이 끝(2019Q1)보다 뒤입니다".
- 전망 구간의 외생이 비었을 때 오류가 워크파일 API의 처방(`wf.fill(...)`·`exog_fill='last'`)을 말하던 것 — 명령줄의 처방(가정 세트 `ASSUMPTIONS/이름.csv` · `equion.toml [forecast] fill`)을 말합니다.
- 모형 include가 돌고 돌 때 같은 고리가 두 번(어느 모형에서 들어갔는지만 달리) 나오던 것 — 한 번만.
- 엑셀 97-2003(`.xls`)을 읽는다고 적었지만 `xlrd`가 필수 의존성이 아니라 읽지 못하던 것 — 도움말에서 빼고, `xlrd`가 없으면 "엑셀 97-2003 파일(.xls)은 읽지 못합니다 — 엑셀에서 .xlsx나 .csv로 저장해 넣으세요"로 거절합니다(`data add`·`data preview`·`data define`·받은 상자).
- **같은 프로젝트에서 명령을 한꺼번에 돌려도 고친 것이 사라지지 않는다.** Claude Code가 명령 여럿을 나란히 돌리거나, Desk와 터미널, 흐름(.eqs)과 터미널이
  같은 프로젝트를 고칠 때 `adopt` 셋을 같은 순간에 하면 블록 파일의 줄과 채택표 항목이 사라지고(성공이라고 찍은 것까지), 나머지는 트레이스백(`.tmp-h0002`
  이름 겹침 · `*.tmp-equion` 접근 거부)으로 끝났다. 이제 정의 파일을 읽어 고쳐 쓰는 일·바뀜 기록 번호·기록 이름 정하기·`work/log.jsonl`에 줄 더하기를
  프로젝트 잠금(`work/.lock`) 안에서 한다. 다른 명령이 쥐고 있으면 기다리고(기본 30초, `EQUION_LOCK_TIMEOUT`), 그래도 안 되면 "다른 명령이 이 프로젝트를
  고치는 중입니다 …"와 함께 종료 코드 3. 읽기만 하는 명령(`work list`·`history list` 등)은 잠그지 않는다.
- **같은 추정·전망·과거 재현·분석을 여럿 한꺼번에 돌려도 모두 다른 이름으로 남는다.** `est demand:CN` 여섯을 동시에 하면 하나만 남고 넷은
  `FileExistsError .tmp-cn_0001` 트레이스백, 하나는 이름을 주지도 않았는데 "이미 있는 기록 … (다른 이름으로 --as)"였다. 이제 이름은 계산을 다 한 뒤
  잠금 안에서 정하고(`cn_0001`~`cn_0006`), 전망의 저절로 정한 이름(`2026-11_base`)은 그사이 다른 전망이 먼저 썼으면 다음 이름(`_2`)으로 바꿔 쓴다.
  `--as`로 준 이름이 겹치면 지금처럼 입력 오류.
- **다른 프로그램(엑셀·동기화·백신)이 파일을 쥐고 있어도 반쯤 바뀐 채 남지 않는다.** 채택표를 엑셀이 열어 두면 `adopt`가 블록 파일만 바꾸고 종료 코드 1로
  끝나 다음 명령이 그것을 '바깥' 고침으로 적었고, `log.jsonl`을 쥐면 `est`가 목록에 없는 기록 폴더를 남겼다. 이제 파일 여럿을 바꾸는 일은 임시 파일을 다
  쓴 뒤 한 묶음으로 바꾸고 하나라도 바꾸지 못하면 이미 바꾼 것을 되돌리며, 기록은 `log.jsonl`을 열 수 있을 때만 옮긴다. 알림은 "다른 프로그램(엑셀·동기화·
  백신 등)이 EQUATIONS/adopted.toml을(를) 쓰고 있어 바꿀 수 없습니다 — 그 프로그램에서 닫거나 … 아무것도 바꾸지 않았습니다"와 종료 코드 3(트레이스백 없음).
  블록 파일을 쥐고 있을 때 `adopt`가 "없는 부품"이라고 하던 것도 그 파일을 읽을 수 없다고 알린다. Desk의 가정 표 저장도 같은 글로 알리고 임시 파일을 남기지 않는다.
- **계산만 하는 명령(`hs`·`sim`·`est`)은 바뀜 기록 검사가 읽지 못한 파일 하나 때문에 멈추지 않는다** — 경고(표준오류)를 남기고 그 파일만 건너뛰며 다음 명령 때
  다시 본다(전에는 `PermissionError` 트레이스백).
- **줄바꿈(CRLF)만 바뀐 파일에서도 앞의 바뀜을 되돌릴 수 있다.** Windows의 편집기·git autocrlf·Python `write_text`가 줄바꿈만 CRLF로 바꾸면 그 앞의 `adopt`를
  `history revert`할 때 "같은 곳을 고쳐서" 종료 코드 3이었고, `history show`는 모든 줄이 바뀐 것처럼 보였다. 이제 줄바꿈을 맞춘 뒤 견주고(차이는 "줄바꿈만 바뀜
  (LF → CRLF) — 내용은 같습니다"), 쓸 때는 지금 파일의 줄바꿈을 따른다 — CRLF 블록 파일에 `adopt`해도 고친 줄만 LF가 되지 않는다.
- 같은 프로젝트에서 `run FLOWS/monthly.eqs` 둘을 동시에 하면 하나가 `FileNotFoundError … series.toml.tmp-equion`(또는 받은 상자의 파일)로 끝나던 것을 고쳤다 —
  임시 파일 이름이 프로세스마다 다르고, 받은 원자료 넣기·자료 회차 만들기가 잠금 안에서 돈다(뒤의 실행은 받은 상자가 빈 것을 본다). 스크립트의 단계 기록
  (`{sim:base}` 등)은 그 실행이 만든 기록만 잡는다(다른 흐름이 동시에 만든 전망을 제 것으로 잡아 `report add`가 멈추던 것). 노트를 같이 실행하면 뒤의 것이
  지금 노트의 같은 블록에 결과 구역을 넣는다.
- `equion compare sim:a sim:b`가 `FileNotFoundError … stats.csv` 트레이스백으로 끝나던 것을 고쳤다 — 전망 기록은 연간 증가율을 나란히(둘이면 차이도) 보이고,
  요인으로 나누려면 `equion an split`을 안내한다.
- 변수가 100개 넘는 모형의 과거 재현에서 pandas `PerformanceWarning`(조각난 표)이 쏟아져 스크립트 단계 줄·실행 카드의 결과 대신 들어가던 것을 고쳤다(HS 기록의
  해·실측 표를 한 번에 만든다).
- 새 프로젝트에서 `equion block add single "IPQ c IPQ(-1)"`가 "없는 블록 single — 먼저 block define"으로 멈추던 것을 고쳤다 — Desk처럼 모형 밖 개별 식 블록
  `single`을 처음 쓸 때 만든다(설명 '개별 식', 어느 모형에도 넣지 않음, 바뀜 기록 `block define single` · `block add single` 둘). 다른 없는 블록은 지금처럼 오류.
- **해가 없는 동시 블록이 '정상'으로 수렴하던 것**: `CN = Y`(계수 고정)와 `Y = CN + I + G`처럼 해가 없는 블록에서 풀이법(hybr·lm 등)이 값을 1e18까지
  키우면 정규화 잔차 `|r| / (1 + |좌변| + |우변|)`가 반올림으로 0이 되어 '정상'(max_resid 0)으로 받아들였고, 그 값이 다음 기의 시차(`Y(-1)` → `I`)로
  흘렀다. 이제 수렴으로 보인 해를 한 번 더 확인한다 — ① 값이 모두 유한한지 ② 식의 크기(1 + |좌변| + |우변|의 최댓값)가 시작값의 100만 배(`GROWTH_MAX`)를
  넘지 않는지 ③ 행·열 크기를 맞춘 자코비안의 1-노름 역조건수가 `1e-12`(`RCOND_MIN`) 이상인지(변수 둘 이상인 블록). 어기면 그 방법은 실패로 치고 다음
  방법으로, 모두 실패하면 실패 정책(`on_fail`, 기본 실측 대체)대로 — 실패한 해는 다음 기로 흐르지 않는다. 상태 줄에 까닭이 남는다
  ("해가 없어 값이 끝없이 커집니다(발산 …)" · "자코비안이 특이합니다 … 식이 서로 종속이거나 서로 맞지 않습니다").
- **서로 종속인 식이 아무 값으로나 '정상'이던 것**: 통계상 불일치를 두 번 적은 `Y = CN + I + G + SD`와 `SD = Y - CN - I - G`, 또는 `A = B + G`와 `B = A - G`는
  어느 값에서나 잔차가 0이라 시작값(SD = 1.0 등)이 그대로 '정상'이었다. 이제 그 기간은 실패 대체이고 "식이 서로 종속이라 해가 하나로 정해지지 않습니다
  (자코비안 특이 — 크기를 맞춘 역조건수 …)"라고 알린다. `equion assemble`(조립 검사)도 계수·자료 없이 찾아 **문제**로 알린다 — "서로 종속인 항등식
  demand:Y · demand:SD — 같은 관계를 두 번 적어 블록(CN·Y·SD)의 해가 하나로 정해지지 않습니다"(그런 모형은 `hs`·`sim`이 풀지 않는다, 종료 코드 3).
  엔진 API는 `ModelSystem.dependent_identities()`. HS 기록의 '알아서 한 것'도 실패 대체의 까닭(종속·특이·발산)을 함께 적는다.
- **stacked MCE가 풀지 못한 해를 '정상' 상태로 남기던 것**: 전 기간 동시 Newton이 수렴하지 못하면(위 확인에 걸린 경우 포함) 이제 그 기간의 미지수에 실패
  정책(`on_fail`)을 적용하고 상태를 `fallback`(값이 하나도 없으면 `failed`)으로 — 전에는 마지막 반복값이 남고 상태는 그대로였다. `on_fail='stop'`이면 멈춘다.
- **log·dlog에 0 이하 값이 '결측'으로 적히던 것**: `log(DY) c R`(DY에 음수)이 "안쪽 결측 50기 빠짐 · 결측으로 표본 끝 2019Q4 → 2019Q3"라고 했다(자료에는 결측이
  없다). 이제 까닭을 나눠 "안쪽 50기 빠짐 — log·dlog 안의 값이 0 이하 50기(결측이 아님)"처럼 말하고, 결측과 섞이면 둘 다 센다. 표본이 구간의 3/4보다
  작아지면 "표본이 크게 줄었습니다 — 구간 1970Q1~2019Q4 200기 가운데 148기만 추정에 씀"을 더한다. 추정 객체에 `sample_drops`
  (`missing`·`domain`·`why`)가 생겼고 라이브러리의 관측치 로그 줄도 같은 까닭을 적는다. 표본·계수는 그대로다.
- 받은 원자료에 단위 줄이 빠지면(`unit_row`가 있는 출처) 틀 검사를 통과하고 첫 기간이 단위로 읽혀 말없이 사라지던 것(`meta.json`의 단위가 `"221.741"`) — 단위 줄의 시점 칸이 기간이거나 채운 칸이 모두 수이면 그 줄과 칸 위치·값(`A2 '1970Q1'`)을 말하고 거절한다(시점이 열로 가는 표의 `unit_col`도 같게). `data preview`도 같은 까닭을 보인다.
- 일부 기간만 든 파일·지난달 파일이 받은 상자로 오면 '틀 검사 통과'로 들어가 회차가 줄거나(200기 → 8기) '바뀐 것 없음 ✓'으로 옛 회차로 돌아가던 것(종료 코드 0) — 받은 파일을 출처가 지금 읽는 파일과 견주어 시리즈의 시작이 늦거나 끝이 이르면 넣지 않고(`data inbox`의 상태 '기간이 줄어듦'), 자료 만들기는 지금 회차보다 짧은 자료를 거절한다(받은 파일을 넣기 전에 보므로 아무것도 바뀌지 않는다). 그래도 만들려면 `equion data build --allow-shorter`. 명령줄은 종료 코드 3, 스크립트(`.eqs`)에서는 그 단계를 `!`로 남기고 지금 회차로 이어 간다.
- 옛 회차로 돌아가는 것이 말없던 것 — `data build --use`·`data use`가 더 옛 회차나 끝이 이른 회차로 바꾸면 `!` 줄로 알리고(`--json`은 `warnings`), 스크립트에서는 그 단계가 `!`.
- `milestone restore`가 자료 정의(`DATA/series.toml`)를 그때로 돌리면서 아무 말이 없어 다음 월간 실행이 말없이 이정표 때 자료로 돌아가던 것 — 회차는 그대로라는 것과 이정표 때 회차로 바꾸는 법(`data use`), 자료 정의가 그때의 원자료를 가리키게 되었다는 것과 지금 원자료를 계속 쓰는 법(`history revert <바뀜> --file DATA/series.toml`)을 알린다(`--json`은 `data`). 그 뒤의 자료 만들기는 짧아진 자료라 거절된다.
- 손으로 지운 회차 폴더의 이름을 내용이 다른 새 회차가 다시 받아 옛 기록·보고서가 다른 자료를 가리키던 것 — 회차 이름은 다시 쓰지 않는다(만든 회차 장부 `work/data/ids.txt`와 기록·이정표·`equion.toml`이 가리키는 이름을 건너뜀 — 기록 번호와 같은 규칙).
- `data list`가 지금 회차의 폴더가 없으면 그렇다고 알린다. 받은 파일에 정의에 없는 새 열이 있으면 `equion data define 출처 --series 이름=열`을 권하고, 쓰는 열이 없어 거절될 때는 새 파일에만 있는 열을 함께 보인다. `data preview --rows N`이 글 출력에서도 N줄(전에는 늘 6줄).
- `[forecast] assume = "base"`(또는 `addfactors`, 시나리오의 `base`·`addfactors`)처럼 이름을 적었는데 파일이 없으면 다른 이름과 같이 오류(어디에 적었는지와 할 일) — 이름을 적지 않았을 때만 가정·보정항 없이 풀고 '알아서 한 것'에 그렇다고 적는다.
- `hs`(블록 HS·`ident --check`·분석의 기본 구간도)의 구간이 자료 밖이면 파이썬 API의 처방('늘리려면 extend') 대신 자료 구간과 명령줄의 처방(`--range` · `[hs] range` · `data list`·`data diff`)으로.
- `report update`·`report check`가 옛 회차에서 계산한 기록을 '더 새 기록'으로 골라 제목은 새 회차인데 구역은 옛 회차가 되던 것, 몇 달 뒤 옛 보고서를 고치면 뒤 회차의 전망이 그 제목 아래 끼던 것 — 바꿔 낄 기록은 보고서가 다루는 회차에서 계산한 것만(아래 '바뀜').
- 보고서에 전망의 외생변수 행(`report add … --rows Y,G --show yoy [--annual]`)이 날것의 KeyError(`G_증가율`·`G_전년동기비`)로 멈추던 것 — 외생변수도 기록의 수준에서 같은 셈으로 증가율을 낸다. 외생의 기준선 대비(`--show diff`)는 알기 쉬운 글로, 없는 이름은 내생·외생 목록과 함께 거절.
- 큰 모형의 전망에서 pandas PerformanceWarning이 수십 줄 나던 것(`projects/sim.py`) — 열을 모아 한 번에 만든다. 스크립트 단계 줄·실행 카드의 '결과'에 경고(또는 선행변수 `[WARN]` 줄)가 결과 줄 대신 보이던 것 — 파이썬 경고와 `[WARN]` 줄은 따로 모아(같은 경고는 한 번 · 몇 번인지) 카드의 '경고'와 단계 출력(`steps/NN.txt`)에 둔다.
- 선행변수(`I c Y(+1) R`)가 있는 모형의 명령줄 전망이 '정상 0 · 실패 8'로 비고 파이썬 API에만 있는 `mce=True`를 권하던 것 — 아래 '바뀜'.
- 스크립트 단계의 까닭이 여러 줄 오류의 첫 줄('…넣지 못했습니다(아무것도 넣지 않음):')에서 잘려 어느 파일·어느 열인지가 `steps/01.txt`에만 있던 것 — 까닭 줄까지(줄 수·글자 수 한도 안에서) 이어 단계 줄·끝 줄·`work show`·카드에.
- `est main`·`est demand`·`est CN`이 '방정식 형식 오류: 최소 2개 항 필요'로 끝나던 것 — 모형·블록 이름이면 `est 이름 --adopted`를, 목표변수 이름이면 부품(`demand:CN`)과 후보 식 쓰는 법을 권한다.
- `--fail-on`의 알림 줄에 같은 HS 기록이 두 번(확인 단계가 가리킨 것까지) 나오던 것.
- `run x.eqs --from N`으로 건너뛴 단계의 기록(`{sim:base}`·`{hs}`)이 다른 자료 회차의 가장 새 기록을 쓰던 것 — 지금 회차에서 계산한 것만 쓰고(알아서 한 것에 회차와 함께), 없으면 옛 회차의 기록을 쓰지 않고 까닭과 함께 멈춘다. 실행 안의 `{…}`는 전처럼 그 실행이 만든 기록이 먼저다.
- 큰 모형의 `assemble`이 내생·외생 수백 개와 연결 150여 개를, `hs`·`sim`의 '알아서 한 것'이 채택 계수·새로 추정한 식 수십 개를 다 늘어놓던 것 — 수와 앞의 몇 개(연결은 블록 쌍마다 수와 변수 몇 개), 전부는 `--json`·조립 명세. 큰 동시 블록은 크기(변수 수)를 적는다(작은 모형의 글은 그대로).

## 0.9.0 — 2026-11-12

비선형 추정(D64)과 Equion Desk 2차판(D50~D62 — 설치본 `desk-v0.2.0rc2`)의 패키지 쪽이 든 판.

### 추가
- **비선형 추정(D64)**: c(n) 식에 `@inst`를 붙이면 비선형 2단계 최소제곱(`tsls` — 추정법 이름 `NL-TSLS`, Sargan 과대식별 검정).
  시스템 객체(`wf.system`)가 계수에 비선형인 식을 받는다 — NL-OLS · NL-SUR(반복 가능) · NL-2SLS · NL-3SLS · 비선형 FIML, 같은 c(n)은 식 사이
  공유 계수, 시작값은 `start=`나 식 끝의 `@start`. 기울기·FIML의 야코비안은 식의 기호 미분으로(해석적), 계수에 선형인 식이면 선형 추정과 같은 값.
  `equion an system 블록`이 비선형 블록 식도 — 블록 파일의 c(n)은 식마다 따로(번호를 이어 붙임), 같은 계수로 묶으려면 `--shared`. 레시피 R66.
  식이 수가 아닌 기간(log(음수) 등)은 표본에서 빼고 알린다. 식별되지 않는 계수(곱으로만 든 c(2)*c(3) 등)는 표준오차를 내지 않고 알리며,
  발산하거나 추정한 계수에서 식이 수가 아니면 오류(시작값을 바꾸라는 안내)다.
- **요인 나누기(D59)**: `equion an split "sim:앞 sim:뒤" [--vars Y,CN]`이 두 전망 기록의 연간 성장률 바뀜을 **자료 → 가정 → 식** 차례로 하나씩 바꿔
  다시 풀어 나눕니다 — 식은 기록의 조립 명세, 자료는 기록의 자료 회차, 가정은 기록에 적힌 외생·보정항 경로(지금 파일과 무관). 단계마다 다시 푼 값과,
  기록과 다시 푼 값이 다르면 그 차이('나머지')도 보입니다. 레시피 R63.
- **시점이 열로 가는 표 · 여러 줄 머리(D60)**: 불러오기 틀에 `time_axis = "columns"` · `time_row` · `name_col` · `unit_col` — 줄마다 시리즈 하나인 통계표를
  읽습니다(시점 줄의 앞쪽 글 열은 건너뛰고 '단위' 열은 단위로, 칸 위치는 원래 표 기준). `header_row = [1, 2]`는 위 줄의 병합 칸을 이어 붙인 이름.
  시점 꼴 `2018 1/4`(분기)도 읽습니다. `data preview·define`의 `--time-axis`·`--time-row`·`--name-col`·`--unit-col`, `--header-row 1,2`. 레시피 R64.
- **이정표와 묶어 보내기(D61)**: `equion milestone make · list · show · restore`(`p.milestone_make`·`milestone_diff`·`milestone_restore`·`milestones`) —
  그때의 정의 파일 사본 · 자료 회차 · 고정한 기록을 `work/milestones/이름/`에 두고, 지금과 견주고, 정의를 그때로 되돌립니다(바뀜 기록에 남는다).
  `equion bundle make [--raw] [--records keep|all|none]`(`p.bundle`)이 정의 · 노트 · 보고서 · 지금 자료 회차(와 넣는 기록이 쓰는 회차) · 이정표 · 남길 기록을 zip 하나로,
  `equion bundle open 묶음.zip 폴더`(`Project.from_bundle`)가 빈 폴더에 풀어 엽니다(폴더 밖을 가리키는 경로는 거절). 레시피 R65.
- **시나리오를 명령으로(D55)**: `equion scenario list · show · define 이름 --shock POIL=+20% --shock R=+0.5@start:start+3 --addfactor demand:CN=-0.2 · remove 이름`
  (`p.scenarios()`·`p.scenario_define`·`p.scenario_remove`)이 `SCENARIOS/이름.toml`을 씁니다 — 충격 한 줄은 `변수=크기[%][@처음[:끝]]`, 준 것만 바꾸고 주석은 그대로,
  쓰기 전에 변수·식·가정 세트·모형·기간을 검사합니다. 바뀜 기록에 남습니다. 풀이(`sim`)가 시나리오를 읽을 때도 같은 검사를 씁니다. 레시피 R61.
- **노트에 블록 더하기(D57)**: `equion note add 노트 --line "est 'I c Y' --for demand:I" --record an:… --title 글`(`p.note_add`)이 노트 끝에 ```` ```equion ```` 블록을
  더합니다 — 명령 줄은 실행하지 않고 블록만, 기록은 그 명령과 결과 구역까지. 노트가 없으면 만듭니다. 레시피 R62.
- **기초 통계 분석(D50)**: `equion an stats`(기술 통계 — 관측치·평균·표준편차·사분위·왜도·첨도·Jarque-Bera) · `an corr`(상관 — 피어슨·스피어만, p값,
  색 격자 차트) · `an acf`(자기상관·편자기상관·Ljung-Box Q, 막대 차트와 띠) · `an granger`(쌍별 그랜저 인과 — 시차 지정, 쌍마다 공통 표본) ·
  `an hist`(히스토그램) · `an xcorr`(교차상관 corr(x_t, y_{t−k})) — 계산은 `equion.stats`의 `describe`·`correlation`·`acf`·`pacf`·`correlogram`·
  `ccf`·`histogram`·`granger_causality`·`granger_table`(자체 구현). 계산이 있던 `an fevd`(분산분해)·`an convert`(주기 변환)·`an stochastic`(확률적 모의)도
  분석으로 등록했습니다. 등록부의 분석마다 받는 대상의 수(`Analysis.count` — one·two·many·any)를 적습니다. 결과 카드의 차트에 막대·색 격자·산점도가
  더해졌습니다(`reporting.markdown.vega_bar`·`vega_heat`·`vega_scatter`).
- **묶음과 식 한 줄 명령(D51)**: `equion group list · define 이름 --series A,B [--desc 글] [--transform dlog] · remove 이름`(`p.group_define`·`p.group_remove`)이
  `equion.toml`의 `[group]`을, `equion block add 블록 "식" [--desc 글] [--from 블록:목표] · block remove 블록:목표`(`p.part_add`·`p.part_remove`)가 블록 파일의
  식 한 줄을 더하고 뺍니다 — `--from`은 다른 블록에서 옮기기, 빼면 채택표의 그 줄도 빠집니다. 한 블록에 같은 목표는 하나, 없는 시리즈·블록은 거절합니다.
  주석·차례를 지키고 바뀜 기록에 남깁니다.
- **명령 한 줄 실행기(D52)**: `equion.cli.line.run_line(폴더, "est demand:CN")`이 명령줄(`equion …`)과 같은 일을 같은 프로세스에서 하고 종료 코드·출력 글·새 기록·
  새 바뀜 기록을 돌려줍니다(`LineResult`). 새 프로젝트와 Python 스크립트는 받지 않습니다. `catalog()`는 명령줄 정의에서 명령·인자·옵션 목록을 뽑습니다 —
  Equion Desk의 명령 창이 씁니다.
- **추정 기록이 계수 공분산을 말합니다**: `equion est … --cov white|hac`로 견고한 표준오차를 고르면 기록(`record.json`의 `cov` — 종류·이름·시차),
  카드(`계수 공분산` 줄), 명령줄의 짧은 글(`[공분산 HAC(…)]`)에 적습니다. 전에는 t값이 다른 까닭이 기록에 남지 않았습니다. 보통 공분산이면 `cov`는 `null`이고
  출력은 그대로입니다.

- **원자료 미리보기와 자료 정의 쓰기**: `p.data_preview(파일, header_row=…, unit_row=…, missing=…, thousands=…)`(명령줄 `equion data preview`)가
  원자료를 읽은 그대로의 줄과 그 틀로 읽은 결과(주기·구간·열마다 값의 수·결측으로 읽은 칸)로 보여 줍니다 — 아무것도 쓰지 않고, 틀이 맞지 않으면
  예외가 아니라 까닭(칸 위치)을 돌려줍니다. `series={…}`를 주면 열 하나를 변환대로(주기 변환·채움·계절조정) 만들어 본 값도 줍니다.
  `p.data_define(출처, file=…, 틀…, series={이름: 열 또는 {column, unit, desc, convert, seas, scale, fill}})`(명령줄
  `equion data define 출처 --file 파일 --series 이름=열 --set 이름.키=값`)이 `series.toml`에 출처(불러오기 틀)와 시리즈를 더하거나 고칩니다 —
  쓰기 전에 새 내용 전체와 원자료의 열·변환을 검사하고(문제가 있으면 아무것도 쓰지 않음), 주석·순서는 그대로 두며, 바뀜 기록에 남깁니다.
  레시피 R59. `load_defs(…, series_text=…)`는 파일 대신 글을 검사합니다.
- **모형·블록 정의 쓰기**: `p.model_define(이름, blocks=…, include=…, exclude=…, desc=…)`(명령줄 `equion model define 이름 --blocks a,b --include m
  --exclude 블록:목표 --desc 글`)이 `equion.toml`의 `[model.이름]`을 더하거나 고칩니다 — 준 키만 바꾸고(빈 목록은 그 키를 지움), 쓰기 전에 새 설정 전체를
  검사합니다(없는 블록·모형, include 순환, 블록과 같은 이름 — 문제가 있으면 아무것도 쓰지 않음). `p.block_define(이름, file=…, desc=…)`(명령줄
  `equion block define 이름`)이 `[block]`에 블록을 더하고, 파일이 없으면 머리 주석만 있는 빈 블록 파일(`EQUATIONS/<이름>.txt`)을 함께 만듭니다.
  둘 다 주석·순서를 지키고 바뀜 기록에 남깁니다. `load_config(…, text=…)`는 파일 대신 글을 검사합니다.
- **보기(`VIEWS/*.toml`)**: 어느 시리즈를 어떤 모양(수준·전기비·전년동기비·연간·기준선 대비)으로 볼지를 이름으로 적어 둡니다 —
  `p.view_define(이름, series=…, show=…, title=…, range=…)`(명령줄 `equion view define 이름 --series Y,CN --show yoy --title 글`)이 쓰고
  `p.views()`(`equion view list`)가 읽습니다. 준 것만 바꾸고(빈 글은 그 키를 지움) 주석은 그대로, 시리즈 이름이 자료에 있는지 본 뒤 쓰며, 바뀜 기록에
  남깁니다. 보기는 결과를 만들지 않습니다 — 과거 재현·전망·시나리오의 결과를 같은 시리즈·같은 모양으로 다시 보는 데 씁니다(형식은 `docs/reference/formats.md`).
- **파일 하나만 되돌리기**: `equion history revert h0007 --file equion.toml`(`History.revert(…, files=[…])`)이 그 바뀜이 고친 파일 가운데 고른 것만
  앞 내용으로 되돌립니다 — 파일 여럿을 고친 바뀜에서 하나만 물릴 때. 그 바뀜이 고친 파일이 아니면 오류이고 아무것도 쓰지 않습니다.
- **Desk에 알리기**: `equion desk show <이름>`(`p.desk_show(이름)`)이 Equion Desk(데스크톱 앱)에 그 화면을 열어 달라고 알립니다 — 기록(`est:…`·`hs:…`·
  `sim:…`·`an:…`·`run:…`)·제안(`prop:…`)·자료 회차(`data:…`)·부품(`블록:목표`)·모형(`model:이름`)·파일 경로·화면 이름. 이름을 확인한 뒤
  `work/desk/requests.jsonl`에 한 줄을 덧붙일 뿐이고(화면 이동만 — 계산하거나 바꾸지 않습니다), 패키지는 앱을 불러오지 않습니다.

### 바뀜
- **CSV 원자료의 줄 번호는 편집기의 줄 번호(D62)**: 빈 줄도 한 줄로 셉니다(전에는 빈 줄을 버리고 셌습니다) — `header_row`·`unit_row`·`time_row`와 칸 위치(`C4`)가
  편집기에서 보는 그대로입니다. 빈 줄이 든 CSV를 옛 줄 번호로 정의했다면 미리보기(`equion data preview`)로 확인해 고칩니다(아주 빈 줄은 읽을 때 건너뜁니다).
- **불러오기의 시점 읽기(D62)**: `2018/1/4` · `2018-1/4`는 분기로 읽고(달로 읽지 않는다), 끝의 잠정치·각주 표시(`p)` · `(p)` · `*` · `1)`)는 떼고 읽습니다.
  반기(`2018 1/2` · 상반기)는 오류로 알립니다. 해가 1800~2200 밖으로 읽히면(`Jan-18`) 오류입니다. 엑셀의 숫자 칸 `2018.1`은 10월(1월은 `2018.01`)입니다.
  시점 줄·열의 앞뒤 글 칸(단위 · 비고 · 합계 · '주: …')은 건너뛰되, 기간처럼 보이는 칸(네 자리 해로 시작)은 건너뛰지 않고 읽지 못하면 칸 위치와 함께 알립니다.
- **이름의 이어 붙이기(D62)**: 위 머리줄의 빈 칸이 왼쪽 글을 잇는 것은 더 위 줄에서 새 무리가 시작한 열에서 멈춥니다(세로 병합 · 무리의 경계).
  시점이 열로 가는 표에서 값이 하나도 없는 줄(무리 제목 · 빈 줄 · 각주)은 시리즈가 아닙니다 — 카드의 '알아서 한 것'에 적습니다. 칸 안의 줄바꿈은 빈칸 하나로.
- **이정표(D62)**: 노트·보고서는 이정표에 넣지 않고 되돌리지도 않습니다(글이다). 견주기·되돌리기는 자료 회차(`[data] vintage`)를 건드리지 않습니다 —
  `MilestoneDiff.defs_same`(정의만 같다)을 더했습니다.
- **Equion Desk의 작업 프로세스는 Python을 돌리지 않습니다(D62)**: 노트의 Python 블록과 스크립트의 `py` 단계는 Desk에서 '거절'로 끝나고 터미널에 붙일 명령을
  알립니다(환경 변수 `EQUION_NO_PYTHON`). 명령 창은 다른 프로젝트(`-p`)·`--threads`·`--watch`·`guide skill --install`을 받지 않습니다.
- **노트·스크립트의 줄은 그 프로젝트에서만**: `-p`/`--project`(줄인 `--proj` 포함)가 든 줄은 허용 목록이 거절합니다.
- **기록에 적는 명령**: 프로젝트 고르기(`-p 폴더`)는 빼고 절대 경로는 프로젝트 기준(밖이면 파일 이름만)으로 적습니다 — 묶어 보내도 이 PC의 경로가 남지 않게.
  Python에서 돌린 분석 기록의 명령은 따옴표와 옵션까지 적어 그대로 다시 돌릴 수 있습니다(`an unitroot 'dlog(Y) R'`).

### 고침
- **시스템 객체**: `restrict`를 글자(`"c(2) = c(5)"`)로 주면 저장한 설정이 글자 하나씩 쪼개져 표 머리가 깨지고 다시 열 때 그 시스템이 빠졌다.
  시스템 식의 `@smpl`·`@coef`를 말없이 무시하던 것은 오류로(표본은 `wf.smpl`), `pdl(…)` 줄은 계수를 고정한 식을 만들 때 실패하던 것을
  처음부터 알기 쉬운 오류로, c(n) 줄의 `ar(…)`은 `KeyError` 대신 알기 쉬운 오류로. 선형 FIML도 `start` 사전을 받는다.
- **SUR·3SLS·FIML에 잔차가 0인 식(완전히 맞는 식)이 있으면** 계수 0·표준오차 0이 나오던 것을 오류로 알린다(그 식을 빼라고).
- **식 하나의 NLS**: 시작값에서 식이 수가 아닌 관측치가 있으면(음수의 분수 거듭제곱 등) 시작값을 그대로 돌려주던 것을 오류로. 계수가 곱으로만
  들어 식별되지 않으면 표준오차를 내지 않는다.
- **`an system`을 같은 프로젝트 객체로 다시 부르면** 지난 식이 남아 '같은 목표변수의 식이 둘 이상'으로 실패했다(Python API에서만 — 명령줄은 늘 새 프로세스).
- **월간 전망의 가정·판단 값(0.8.0부터)**: 기간 라벨을 글자로 견주어 `2020M10`~`M12`의 가정이 '전망 앞'으로 빠졌습니다 — 12달 가정을 준 월간 `equion sim`이
  실패하거나 가을 이후 가정·판단 값을 쓰지 않았습니다. 기간으로 견줍니다.
- **요인 나누기**: 내생변수의 충격 · 대소문자가 다른 식 보정(`Demand:cn`)을 다시 주지 않아 '나머지'로 갔습니다. 전망 구간 안의 외생 실측(값의 종류 '실측')의
  개정을 '가정'으로 셌습니다 — 가정·채움 칸과 시나리오 충격 칸만 기록의 값으로 씁니다. 같은 초에 만든 두 기록은 적은 차례가 아니라 기록장의 차례로.
  변수 이름의 대소문자 · 표본(`--smpl`, 받지 않음) · 빠진 기록 파일도 알기 쉽게.
- **묶음**: 넣는 기록·이정표가 쓰는 자료 회차도 넣습니다(옛 회차로 만든 기록을 받은 쪽에서 재연할 수 없었다). equion.toml이 가리키는 다른 자리의 블록 파일·
  판단 값 파일도 넣습니다. 같은 날 다시 묶으면 `_2` · `_3`(앞 묶음을 덮지 않는다), `--out`에 폴더를 주면 그 안에, `workshop/`은 `work/`가 아닙니다.
  지금 자료 회차의 폴더가 없으면 묶지 않습니다. 묶음 열기는 암호·CRC 오류·이상한 명세(`format_version` 없음 등)를 3으로 알리고 반쯤 푼 것을 지웁니다.
- **이정표의 안전**: `milestone.json`이 프로젝트 밖·`work/`를 가리키면(손으로 고친 것 · 조작한 묶음) 견주기·되돌리기를 거절합니다. 사본이 빠진 파일은 지우지
  않고 거절합니다. 이름은 64자까지, `con`·`nul` 같은 이름은 안 됩니다. 손상된 이정표 하나가 목록·정리·묶음을 막지 않습니다.
- **정리(`work clean`)**: 분석 기록이 쓴 기록(요인 나누기의 두 전망 등 — `inputs.records`)도 남깁니다.
- **불러오기의 오류**: 깨진 엑셀 · `.xls`(xlrd 없음) · 세미콜론 CSV · 거꾸로 적힌 시점(이제 읽는다) · 같은 기간 둘(칸 위치) · 줄 번호 0·2.7·글 · 거꾸로 된
  여러 줄 머리가 traceback이나 엉뚱한 메시지 대신 알기 쉬운 오류(명령줄 3)입니다. `time_axis`는 대소문자를 가리지 않고, `name_col = "A,B"`도 받습니다.
- **시나리오의 크기**: `1e999` 같은 무한대는 거절합니다. 새 노트의 제목은 한 줄(줄바꿈·백틱으로 블록을 끼워 넣지 못한다). 노트의 Python 블록은 표준 입력을 비우고 돈다.
- **시나리오 기록의 외생 수준**: `equion sim <시나리오>`의 기록(`levels.csv`)에 충격을 준 외생 변수가 기준선의 가정 경로 그대로 적혀 있었습니다(풀이와 `diff.csv`는
  맞았습니다). 시나리오가 푼 그 경로(예: 유가 +20%)로 적습니다 — 기준선 기록과 다른 외생·전망 앞 기간은 그대로입니다.
- **'낡음'의 범위**: 기록이 낡았는지(`note check`·`report check`)를 볼 때 계산의 입력이 아닌 정의까지 견주었습니다. 보기(`VIEWS/`)는 조립 명세에 넣지 않고 낡음에서
  빼며(보기를 저장해도 기록이 낡지 않습니다), 가정·보정항·시나리오(`ASSUMPTIONS/`·`ADDFACTORS/`·`SCENARIOS/`)가 바뀌면 그것을 읽는 전망 기록만 낡습니다 —
  추정·과거 재현·분석 기록은 그대로입니다.
- **제안·자료 회차 폴더 옮기기(Windows)**: `propose new`와 `data build`가 임시 폴더를 제자리로 옮길 때, 폴더를 지켜보는 프로그램(Equion Desk·백신·색인)이
  방금 쓴 파일을 잠깐 쥐고 있으면 `PermissionError`로 실패했습니다. 작업 기록·바뀜 기록처럼 잠깐씩 기다리며 다시 옮깁니다.
- **줄마다 칸 수가 다른 CSV**: 표 위에 제목 줄이 있는 통계표처럼 첫 줄의 칸 수가 아래 줄보다 적은 CSV는 원자료로 읽지 못했습니다
  (`Error tokenizing data`). 이런 파일은 가장 긴 줄에 맞춰 빈칸으로 채워 읽습니다 — `[source.이름] header_row`로 열 이름 줄을 가리키면 됩니다.
  칸 수가 고른 파일의 읽기는 그대로입니다.
- **기록 폴더 옮기기(Windows)**: 작업 기록·바뀜 기록은 임시 폴더에 쓴 뒤 제자리로 옮기는데, 방금 쓴 파일을 다른 프로그램(백신·색인·폴더 감시)이
  잠깐 쥐고 있으면 옮기기가 거절돼 명령이 실패할 수 있었습니다. 잠깐씩 기다리며 다시 옮깁니다(`equion.work.store.move_into_place`).

## 0.8.0 — 2026-11-11

### 추가
- **프로젝트 — 부품과 조립(0.8 E1, D32)**: 폴더 하나를 `equion.toml`(자료 파일·블록·모형 조립·묶음·HS 기본값)로 다룹니다.
  블록은 방정식 파일 하나, 식 한 줄은 부품 `블록:목표`(예: `demand:CN`)이고, 모형은 블록과 다른 모형을 이름으로 끼워(`include`) 식을 빼서(`exclude`)
  조립합니다. `eqn.project(폴더)` → `Project`: `.assemble`(계산 없이 조립 검사 — 내생·외생·겹친 목표·모르는 변수·외생 자료 끝·블록 사이 연결·풀이 블록),
  `.model`(워크파일 모델 객체로), `.hs`(과거 재현 — 블록 이름이면 블록 HS), `.ident`(항등식을 실측으로 검사), `.used_by`(쓰는 곳),
  바꿔 끼우기(`swap={부품: 식}` — 파일은 그대로). 명령줄 `equion assemble [모형]`·`equion ident 블록:목표 [--check]`,
  예제 프로젝트 `equion new 폴더 --template desk`(가상 분기 모형). 형식은 [`docs/reference/formats.md`](docs/reference/formats.md), 레시피 R48.
- **자료 정의와 자료 회차(0.8 E2, D34)**: 원자료(`DATA/raw/`, 받은 그대로) → 정의(`DATA/series.toml` — 불러오기 틀: 시트·열 이름 줄·단위 줄·
  시점 열·결측 표시·천 단위, 시리즈마다 출처 열·주기 변환·배율·채움·계절조정·단위·설명 / `DATA/derived.txt` — 파생식) → 회차(`work/data/<회차>/` —
  `series.csv`·`flags.csv`(값의 종류: 실측·변환·채움·파생·결측)·`meta.json`·`build.json`(입력 해시·알아서 한 것)·`summary.md`).
  같은 원자료·정의로 다시 만들면 같은 회차를 알리고 새로 만들지 않습니다. 만들어도 지금 회차는 그대로이고 '이 회차로 바꾸기'가
  `equion.toml [data] vintage`를 고칩니다(주석·순서 그대로). 두 회차의 차이(새·없어진 시리즈, 새 기간, 개정의 기간·크기)와
  영향(바뀐 시리즈를 쓰는 식·모형 — 다시 계산하지 않음). 원자료 넣기는 틀로 먼저 읽어 보고 맞을 때만 출처를 바꿉니다.
  흔한 시점 꼴(`2003.Q4`·`2003년 4/4분기`·`2003년 10월`·`2003.10`)과 괄호 음수, cp949 csv를 읽습니다.
  `Project.data_build·data_use·data_list·data_diff·data_impact·data_add`, 명령줄 `equion data list·add·build·use·diff·impact`,
  상대 기간 `Project.span`(`2005Q1:last`·`last-39:last`·`first+3`·`next:12` — `[hs] range`·`hs`·`ident`에서도). 레시피 R49.
- **작업 명령과 기록(0.8 E3, D33·D35)**: 계산할 때마다 `work/<종류>/<이름>/`에 기록(`record.json`·결과 CSV·카드 `summary.md` — 표와
  vega-lite 차트)과 `work/log.jsonl` 한 줄. 기록은 고치지 않는다(다시 계산하면 새 기록). `Project.est`·명령줄 `equion est 부품|"식"` —
  추정·진단·판단 기준(`[criteria]` 기대 부호·진단 p값·|t| 하한 → 통과·걸러짐과 까닭)·단독 모의, 식 글자는 목표가 같은 부품의 후보.
  `adopt est:…` — 채택표 `EQUATIONS/adopted.toml`과 블록 파일의 그 줄(설명은 그대로), 그 뒤 모형은 **채택 계수**로 푼다(다시 추정 없음).
  `compare` — 후보 표(종속변수·표본이 다르면 경고)·HS 기록의 변수별 RMSPE. `hs [모형] --swap 부품=est:…|"식" --vs hs:… --replay hs:…`
  — 조립 명세(`assembly.json`: 식 글자·계수·자료 회차·정의 파일 해시)를 남기고, `--replay`는 지금 파일과 무관하게 그때 그대로 다시 푼다.
  바뀜 기록 `work/history/`(누가·명령·전후·차이 — 명령 밖의 고침은 '바깥'으로) · `history list·show·revert`, `work list·show·pin·memo·clean`.
  출력 객체에 `.md()`(md 렌더러 `equion.reporting.markdown`).
- **전망 기록과 제안(0.8 E3, K4·K6)**: `Project.sim`·`equion sim [시나리오…]` — 가정 세트 `ASSUMPTIONS/이름.csv`(전망 구간의 외생 경로,
  빈 칸은 `[forecast] fill`), 보정항 `ADDFACTORS/이름.toml`(식마다 `last`·`decay`·`mean`·`zero`, 판단 값 CSV), 시나리오 `SCENARIOS/이름.toml`
  (`[[shock]]`·`[[addfactor]]`, 기간은 `start`·`end±N`도). 시나리오면 기준선과의 차이, 칸마다 값의 종류(실측·해·가정·채움), 연간 증가율,
  `--vs`(지난 전망과)·`--vintage`(옛 회차로). 계산한 값은 실측 자리에 쓰지 않는다. `Project.reestimate`·`equion est --adopted --adopt
  never|if_pass|all` — 채택한 식을 지금 자료로 다시 추정하고 기준을 통과한 식만 새 계수(걸린 식은 옛 계수·표시). `Project.propose`·
  `equion propose new|list|show|apply|drop` — 바꿀 내용·까닭·미리 계산한 기록을 먼저 보이고(낡으면 적용하지 않음), 적용은 바뀜 기록에.
  `Project.export`·`equion export 기록… --xlsx` — 값·값의 종류·출처 시트. `[forecast]`·`[criteria]`가 `equion.toml`의 표가 됐다.
  레시피 R50~R52.
- **분석 등록부·노트·보고서(0.8 E4, D37)**: 분석 하나 = 명령 하나 = 기록 하나(`work/an/<이름>/`) = md 카드 하나. 등록부 `eqn.registry`에
  분석 13개 — 보는 분석(요약·단위근 ADF+KPSS·공적분 Johansen/Engle-Granger·식 진단 Chow/CUSUM·예측 평가 DM·동태 안정성·충격 승수),
  만드는 분석(계절조정·파생 — `an keep`이 `series.toml`의 새 시리즈(`made_by`)·`derived.txt` 한 줄로), 부품을 내는 분석(ECM·VAR·VECM·
  시스템 추정 — `an keep`이 식 후보 `est:`로, 계수 그대로). `Project.an`·`keep`, 명령줄 `equion an list·<분석>·--help·keep`(옵션은 등록부에서).
  노트 `notes/*.md` — ```` ```equion ```` 블록을 `equion note run`이 실행해 바로 아래 결과 구역(펼친 md 카드)을 채운다. 블록은 등록부의
  계산·보기 명령만(허용 목록), 손으로 고친 구역은 `--force` 없이 덮지 않고, `note check`가 낡은 구역·없는 기록을 알린다. 보고서
  `reports/*.md` — `report new·add·check·update`: 결과만 보내고(행·전기비·전년동기비·기준선 대비·연간·소수점·차트 — 자료는 보고서 옆
  `_data/`로), 새 기록으로 바꿀 때 같은 모양으로 다시 만들어 숫자의 차이를 보이며 손으로 고친 곳은 차이로 알린다. 레시피 R53~R55.
- **Equion 스크립트와 재연(0.8 E5, D36)**: `FLOWS/*.eqs` — 한 줄이 `equion` 명령 하나(앞의 `equion`은 빼도 된다), `# 주석` · `## 제목`(단계 묶음) ·
  `param 이름 = 값 …` · `{이름}`(매개변수·`{vintage}`·`{last}`·`{today}`·`{model}`·`{run}`·앞 단계의 기록 `{hs}`·`{sim:base}`) ·
  `expect 대상 조건 --stop·--flag`(HS `Y.rmspe`·전망 `Y.growth[2021]`·추정 `r2`·`failed` …) · `run 다른.eqs`(포함) · `py x.py`(Python 단계,
  명령줄에서만). 반복·조건·셸은 없다 — 등록부의 명령만 돈다(`eqn.registry.allowed(…, where='script')`). `equion run x.eqs [--set] [--from 단계·제목]
  [--dry-run]` → 실행 기록 `work/run/<이름>/`(`run:` — 값을 바꿔 넣은 뒤의 스크립트 `script.eqs`·원래 스크립트 `src/`·정의 사본 `defs/`·
  단계 출력·카드), 단계의 기록·바뀜 기록에는 누가 '스크립트'와 그 실행 이름(`run`). 기준 미달 식·실패 대체 기간은 `!`로 표시하고 계속.
  `equion run --replay run:…` — 프로젝트 사본에서 그때의 정의·받은 원자료·스크립트·매개변수로 다시 돌려 단계마다 숫자를 견준다(프로젝트는 그대로).
  `equion check x.eqs`(실행 없이 — 문법·명령·선택지·{이름}·매개변수·모형·시나리오·부품·노트), `equion script new 이름 --from-records 기록…`
  (작업 기록의 명령으로 초안 — `--as`·`-p`·`--json` 뺌), `equion script export x.eqs --py`(같은 일을 하는 Python — `eqn.script.session`).
  `Project.run_script·check_script·replay_run·new_script·export_script`. 받은 원자료 `DATA/raw/inbox/` — `equion data build --inbox ask|auto`가
  출처와 짝지어(파일 이름 또는 `[source.이름] inbox = "글롭"`) 틀 검사 뒤 넣고 회차를 만든다(하나라도 문제면 아무것도 넣지 않음),
  미리보기 `equion data inbox` · `Project.data_inbox`. 예제 프로젝트에 월간 스크립트 `FLOWS/monthly.eqs`·자료 점검 노트. 레시피 R56~R58.
  **종료 코드(D15 안에서)**: `.eqs`는 멈춘 단계의 종료 코드 · `expect --stop`에 걸리면 2 · `--fail-on`에 걸리면 2 · 실행 전 검사 문제·모르는
  `--set`은 3 · `--replay`에 다른 단계가 있으면 2.
- **Claude용 안내와 스킬 초안(0.8 E6)**: 패키지에 모형 작업 안내 `equion/help/guide.md`(꼭 지킬 것 — 계산은 명령으로·결론에 근거 기록·
  결과는 고치지 않음·정의는 명령으로 먼저·"제안만"이면 propose·거른 후보도 기록 / 프로젝트 지도·이름·명령·판단 기준·기록 읽기·분석·노트·
  보고서·스크립트와 월간 작업·종료 코드와 흔한 문제·보고 꼴)와 Claude Code 스킬 초안 `equion/help/skill/SKILL.md`(`name: equion`).
  안내의 명령·분석·허용 목록 표는 명령줄과 등록부에서 만들고 `docs/make_api.py --check`가 코드와 같은지 본다. `equion guide`·`--path`·
  `guide skill`·`guide skill --install user|project`(사람이 시킬 때만, 다른 내용은 `--force` 없이 덮지 않음), `eqn.help`.
  예제 프로젝트에 `CLAUDE.md`(먼저 `equion guide`). 튜토리얼 9편 "프로젝트와 스크립트", 파일 형식에 프로젝트 파일 지도.
- **가이드 9편(`docs/guide/`)**: 사람과 상황별 — 처음 한 시간 · 내 모형을 프로젝트로(엑셀 원자료·불러오기 틀·조립·내 스크립트) · 매달 하는 일 ·
  식 고르기 · 전망과 시나리오 · 분석·노트·보고서 · Claude와 함께 · 막혔을 때 · 자동으로 돌리기. 터미널 세션(`console` 블록 — `$ equion …`)을
  문서 도구가 실제로 실행해 출력을 채우고 CI가 검사한다. 가이드마다 시험하며 확인할 것.
- **문서 체계(D27)**: 시작하기 · 튜토리얼 8편 · 레시피 · 해설 · 참조 · 사례 연구(Klein형) · EViews 사용자 안내 ·
  영문 시작 문서. 시작점은 [`docs/README.md`](docs/README.md)입니다. 문서의 예제는 실제로 돌고, 출력도 실행 결과입니다.
  `python docs/build_docs.py --check`가 CI에서 예제 실행·출력·링크·API 설명과 예제·doctest를 확인합니다.
- **예제 자료 `eqn.datasets`**: `toy_q`(분기 거시) · `toy_a`(연간) · `toy_m`(월간) · `klein_like`(Klein 모형 I 구조). 참 모형을 아는
  가상 자료이며 패키지에 들어 있습니다. 실제 Klein 자료는 이용 조건이 분명하지 않아 넣지 않았고, 직접 구한 파일은 `eqn.datasets.klein(path)`로 엽니다.
- 공개 함수·메서드 전체에 매개변수·돌려주는 것·오류·예제(doctest)를 담은 docstring을 달았습니다. API 참조 `docs/reference/api.md`가 여기서 만들어집니다.
- 예제 스크립트·노트북 `examples/`(문서에서 자동으로 만든다).
- `wf.convert(…, start=, end=)`: 변환할 구간을 고릅니다.
- `TableObject.save`: `.csv`·`.xlsx`·`.html`·`.txt`를 받고, 없는 폴더는 만듭니다.
- 안정성 판정이 `안정`·`단위근`·`불안정`으로 나뉩니다(`StabilityResult.verdict`·`unit_roots`·`explosive`). `stability_path`에 `판정` 열을 더했습니다.

### 바뀜
- 예제 프로젝트(`--template desk`)는 자료 정의·회차를 씁니다 — 원자료 `DATA/raw/toy_q.csv`·`toy_m.csv`, 만들 때 첫 회차를 지금 회차로,
  `[hs] range = "2005Q1:last"`(새 회차로 바꾸면 따라 늘어난다). 자료 파일 하나(`[data] file`)를 쓰는 프로젝트도 그대로 됩니다.
- 필수 의존성 `tomlkit`(정의 파일을 주석·순서를 지키며 고친다, D38).
- **`--json`이면 오류도 JSON**: 표준출력에 `{"error": {"message", "exit_code", "kind", "kind_ko"}}` 하나 — 사용법 오류는 `usage`, 예상 못 한
  내부 오류(종료 코드 1)는 `type`·`internal`·`traceback`도. 종료 코드는 그대로이고, `--json`이 없으면 전처럼 표준오류에 한 줄(`equion.cli.errors`).
- `report new --exist-ok`(있으면 그대로) · `report add --key 이름`(같은 이름의 구역을 그 자리에서 새 기록으로 — 손으로 고친 구역은 `--force`일 때만).
  `[source.이름] inbox` 키. 작업 기록에 `run`(그 기록을 만든 스크립트 실행)·바뀜 기록에 `run`. `FLOWS/*.eqs`도 바뀜 기록에 남는다.
- 노트의 블록은 정의 파일을 바꾸는 줄(`est --adopt`·`an keep`·`an --note`)도 부를 수 없다(전에는 명령 이름만 봤다).
- 보고서의 전망 연간 표 제목은 `(연간 증가율, %)`(전에는 `전년동기비`)이고, 실측과 전망이 섞인 해를 밝힌다(`2020년은 실측 1기 + 전망 3기`).
- `est --adopted`의 글: 옛 채택 계수가 없는 식은 `옛 계수 없음 · … · 채택 안 함 — 옛 계수가 없어 모형은 이 자료로 추정한 계수로 푼다`
  (전에는 `처음 채택`·`채택 없음`이 함께 나와 모순으로 읽혔다). `work list`의 '회차 다름'은 실행 기록이면 끝났을 때의 회차로 본다.
  `work show run:…`은 잘린 기록 수를 `외 n`으로 보인다. 예제의 자료 점검 노트에 항등식 검사 블록.
- `series.toml`의 시리즈에 `made_by`(그 정의를 만든 분석 기록)를 적을 수 있다. 노트·보고서도 바뀜 기록에 남는다(낡음 판정의 입력은 아니다).
- 예제 프로젝트에 판단 기준 `[criteria]`·전망 `[forecast]`과 `ASSUMPTIONS/base.csv`·`ADDFACTORS/base.toml`·`SCENARIOS/oil20.toml`을 더했다.
  프로젝트의 모형은 채택 기록이 있으면 그 계수로 푼다(없으면 지금처럼 지금 자료로 추정하고 알린다).
- `docs/EQUATION_GUIDE.md` → `docs/explain/equations.md`, `docs/API.md` → `docs/reference/api.md`(옛 위치에는 안내만 남김).
- 모델에 같은 항등식을 다시 `append`해도 한 번만 들어갑니다(공백·대소문자 무시).
- `forecast(start, end)`는 `end`가 워크파일 끝보다 뒤일 때만 기간을 늘립니다.

### 고침
- 받은 원자료가 둘째 달부터 짝지어지지 않던 것 — 파일 이름 끝의 날짜·기간 토막을 빼고 짝짓는다(`toy_q_2020Q1` → `toy_q`).
- 보고서·노트·내보내기·스크립트 초안·스크립트의 포함과 Python 단계의 경로가 프로젝트 밖을 가리킬 수 있던 것 — 프로젝트 안만(밖이면 3).
- `--set` 값으로 스크립트의 명령에 선택지를 끼워 넣을 수 있던 것 — 거절(3, 음수는 된다).
- `work clean --yes`가 실행 기록과 그 단계의 기록을 지워 재연할 수 없게 되던 것 — 실행 기록이 가리키는 기록은 남기고, 실행 기록은 `--kind run`일 때만.
- 프로젝트의 하위 폴더에서 명령이 프로젝트를 찾지 못하던 것 — 위로 올라가며 `equion.toml`을 찾는다.
- `work list`가 보일 기록만 연다(기록이 많을 때 빠르게).
- `--log logs/x.log`처럼 아직 없는 폴더를 주면 트레이스백으로 끝나던 것 — 폴더를 만든다(가이드 9를 쓰다 찾았다).
  (모두 사용자 관점의 시나리오 시험 `tests/test_journeys.py` — `docs/TEST_SCENARIOS.md` — 에서 찾았다)
- 선행변수(`X(1)`)가 있는 모델을 `mce=False`로 풀면 경고합니다(선행값으로 실측을 쓴다는 뜻).
- FIML에서 도구변수에 없는 같은 기 설명변수(항등식이 정하는 내생변수)를 외생으로 다루게 될 때 경고합니다.
- 오류 메시지를 더 분명하게 바꿨습니다: 목표변수 중복(어느 식인지와 `drop` 안내), 목표 추적(`control`) 구조 오류의 힌트,
  없는 시점(워크파일 기간과 `extend` 안내), 시리즈와 겹치는 객체 이름(대소문자 무시와 접두사 안내), 주기 변환 지표가 구간을 덮지 못할 때(두 구간 표시).
- `equion --help`에 종료 코드 130(중단)을 표시합니다.
- 계열상관 LM(Breusch-Godfrey) 검정의 보조 회귀에 상수열이 겹쳐 들어가 있었습니다(식에 상수항이 이미 있어도 하나 더). 완전 공선인
  열의 절단이 BLAS에 따라 달라져 p값이 플랫폼마다 달랐습니다(예: 0.405 · 0.468). 이제 상수항이 없을 때만 더합니다 — 결과는
  절단이 맞게 된 경우의 값과 같습니다.
- 안정성: 켤레 근 쌍은 허수부가 양인 쪽을 먼저 보입니다(순서가 LAPACK에 따라 달랐다). '가장 큰 근과 함께 움직이는 변수'에서
  0%로 반올림되는 변수는 보이지 않습니다.
- pandas 4 대비: 엔진 `Model`에 `'2010Q1'` 같은 시점 표기를 주거나, 기간 라벨 인덱스의 시나리오 경로를 저장했다가 다시 열 때
  pandas가 기간 문자열을 직접 해석하지 않게 했습니다(`data/periods.py`의 `locate`·`parse_dates`를 거친다 — 새 pandas에서는 경고, pandas 4에서는 오류였을 것).

## 0.7.0 — 2026-10-30

### 추가
- 추정: WLS · GMM(Hansen J) · LIML · PDL · 누락/불필요 변수 검정(D20), AR(p) 오차항 · 오차수정모형 · 예측 평가(Theil · Diebold-Mariano)(D21).
- 시스템 추정: OLS · SUR · 2SLS · 3SLS · FIML · 식 사이 제약, 모델로 `merge`(D22). VAR · VECM(D23).
- 모델 분석: 동태 안정성(선형화 동반행렬 고윳값) · 시나리오 기여도 분해(Shapley)(D24). 큰 블록의 희소 자코비안 · stacked-time MCE(D25).
- 자료: 시리즈 메타데이터 · 페이지 · 주기 변환 · Denton/Chow-Lin · STL/고전 계절조정(D26).
- 보안: 비밀 값 가리기(`eqn.secret`) · `--redact` · 레거시 pickle 기본 차단(`equion convert`) · 방정식 입력 한도와 퍼징(D18).
- 영문 README, API 목록 자동 생성, 저장소 분리 계획(계획만).
- 상황별 시나리오 시험 641개와 회귀 시험 `tests/test_scenarios.py`.

### 바뀜
- 라이브러리 출력을 `logging`으로(`eqn.verbose`). 공개 버전 번호 하나, 공개·고급·내부 API 구분, `_legacy` 사용 경고(D18).
- 워크파일·번들의 표를 npz로 저장합니다. pyarrow·plotly는 선택 기능입니다(`equion[parquet]` · `equion[plot]`)(D19).
- 의존성을 범위로 두고 `uv.lock`으로 고정했습니다. CI는 3 OS × Python 3.12~3.14와 하한·최신·선택 의존성 없이·기준선·감사를 봅니다(D19).

### 고침
- 시나리오 시험에서 찾은 결함(경계·오용·연/월·명령줄)을 고쳤습니다. 고친 것마다 `tests/test_scenarios.py`에 시험이 있습니다.
- 이미 넣은 제약을 Wald로 검정하면 분명한 오류를 냅니다.

## 0.6.0 — 2026-10-29

- statsmodels를 없애고 회귀·검정을 자체 구현했습니다(OLS 계수·통계가 이전과 같다)(D17).
- NLS 해석적 자코비안(IR 기호 미분). 기간·주기 연산을 `data/periods.py` 한 곳으로 모았습니다(pandas 버전 변화 흡수).
- 강건 공분산(HC0~3 · HAC) · 진단 검정 · 단위근/공적분.

## 0.5.0 — 2026-10-29

- 이름을 `macromodel`에서 **Equion**으로 바꿨습니다(패키지 · import · 명령 `equion`, 별칭 `eqn`, 워크파일 `.eqw`)(D16).
  옛 `.mmw` 워크파일 · `macromodel-run` 보고서 · 레거시 pickle · `MACROMODEL_PARAMS`는 계속 읽습니다.

## 0.4.0 — 2026-10-29

- 명령줄 `run` · `check` · `info` · `new`, 보고서 폴더(`report.html` · `manifest.json`), 종료 코드 약속(D5 · D15).
- 설치형 패키지(D6). 웹 대시보드를 삭제했습니다(D11).

## 0.3.0 — 2026-10-29

- 워크파일 API(라이브러리 1단계): 워크파일 · 표본 · genr · 방정식 · 모델 · 시나리오 · 그래프 · 표 객체(D2~D14).

## 0.2.0 — 2026-10-29

- 엔진 v3: 단일 방정식 파서 · IR · 블록 분해 + Newton · 실패 정책 · 시나리오 · 전망 · 확률적 모의 · 목표 추적 · MCE · TSLS/NLS.

## 0.1 — 2026-05-31

- 첫 스냅샷(태그 `v0.1`).

## 이전 이력(macromodel 시절)

- v2.1 (2026-05-31): 대소문자 무시 매칭, `@seas`, `@d`/`@step`/`@trend`, 시차 범위, `@def`, `@smpl`, `dlog`/`d`/`.gr(N)`, `hs(add_factors=…)`.
- v2.0.1 (2026-05-29): 풀이기의 복합·내생 시계열 항 변환 오류 수정, 방정식 로더 분류 수정.
- v2.0.0 (2026-04-18): AST 기반으로 다시 짬.
- 원본: `equation_model_core.py` v1.4.1 (2025-10-11).
