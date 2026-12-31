# 작업 프로세스 규약 — equion serve

Lectern Studio 의 분석 공간(과 Lectern 0.131~0.137 의 Equion 탭)이 equion 을 띄워 두고 JSON 한 줄씩 주고받는 약속이다. 판 2 부터는 시작 화면·폼·알림까지 equion 이 '화면 자료'로 보내고 Lectern 은 정한 화면 낱말로 그리기만 하므로, equion 에 기능이 늘어도 Lectern 은 그대로 둔다.

## 1. 누가 쓰나

사람이 직접 칠 일은 드물다. Studio 는 분석 공간을 처음 열 때 함께 든 equion 을, 옛 Lectern 은 Equion 탭을 처음 열 때 등록된 equion 을 전체 경로로 띄우고, 프로젝트를 닫거나 프로그램이 끝날 때 끝낸다. 다른 앱도 같은 규약으로 equion 을 쓸 수 있다.

```text
equion serve --stdio 폴더 [--who lectern]
```

- **폴더**: 프로젝트 폴더. 요청의 경로는 모두 이 폴더 안의 상대 경로만 받는다.
- **--who**: 파일의 '한 일' 기록에 남는 '누가'(기본 `lectern`). 터미널의 Claude 가 친 명령은 `claude`, 사람이 친 명령은 `terminal` 로 남아 섞여도 구별된다.

## 2. 주고받는 꼴

표준 입력으로 요청 한 줄, 표준 출력으로 응답 한 줄을 UTF-8 JSON 으로 주고받는다. 한 번에 하나씩 받은 차례로 하고, 응답은 요청의 id 로 짝을 맞춘다.

```text
→ {"id": 1, "op": "outline", "args": {"path": "분기/나라.equion"}}
← {"id": 1, "ok": true, "result": {…}, "seconds": 0.004, "said": ""}
← {"id": 2, "ok": false, "error": "폴더 밖을 가리키는 경로입니다: ../x.equion", "kind": "denied", "seconds": 0.0, "said": ""}
```

- **뜰 때 한 줄**: 요청을 받기 전에 `{"ready": true, "protocol": 3, "equion": "0.15.0", "root": …, "pid": …, "seconds": …}` 을 먼저 쓴다. 폴더가 없으면 `{"ready": false, "error": …}` 을 쓰고 종료 코드 3 으로 끝난다.
- **said**: 그 요청을 하는 동안 엔진이 화면에 찍은 글. 응답 줄과 섞이지 않게 따로 모은다. 표준 출력에는 JSON 줄만 나간다.
- **끝내기**: 표준 입력을 닫거나 `{"op": "bye"}` 를 보내면 받아 둔 일을 마치고 종료 코드 0 으로 끝난다.
- **취소**: 요청 `cancel` 로 하던 일을 멈춘다(0.13.0 — [5절](#5-판-3--진행과-멈춤)). 그 요청이 없는 옛 equion 이면 프로세스를 끝낸다. 파일은 임시 파일에 쓴 뒤 바꿔 끼우므로 어느 쪽이든 반쯤 쓴 채 남지 않는다.

## 3. 요청 스무 가지

표 1. 요청과 하는 일

| 요청 | 받는 것 | 돌려주는 것 | 파일을 고치나 |
|---|---|---|---|
| hello | protocol, client, client_version, ui(판 2) | equion 판, 정한 규약 판, 맞는지, 받는 요청(ops), 판 2 면 쓸 낱말(ui)과 요청 글(prompts), 빠른 실행 줄의 안내 글(quick — 0.12.0) | 아니오 |
| list | folder | 폴더 안의 .equion 파일(하위까지) — 경로·이름·크기·고친 때·고친 차례·제목 | 아니오 |
| outline | path | 파일 개요 — 주기·기간·표본·시리즈·객체(낡음·시나리오)·낡은 결과·최근에 한 일, 판 2 면 객체의 icon 과 머리 한 줄(head) | 아니오 |
| catalog | 없음 | 동작 목록과 폼 모양 — 동작마다 이름·이름표·묶음·인자·선택지·도움말·예, 분석 목록 | 아니오 |
| view | path, name, charts | 파일 개요나 시리즈·객체 하나를 Lectern 문서(md)로 | 아니오 |
| run | path, action, args, opts, values, context, charts, revision | 동작의 결과(md·data·요약), 다시 칠 명령, 고쳤으면 새 개요, 같은 표를 다시 볼 보기 명령(view — 0.13.0) | 동작에 따라 |
| new | path, example 또는 data, freq, start, end, title | 새 .equion 파일의 결과와 개요 | 새 파일 하나 |
| check | path | 형식 검사와 낡은 결과 | 아니오 |
| docs | 없음 | 함께 설치된 사람용 문서 — 문서마다 file · title · group · text(md). group 은 chapter(Lectern 사용설명서의 Equion 장) · guide(따라하기) · manual(사용설명서) (0.10.1, group 은 0.11.1) | 아니오 |
| screen | name, context | 화면 하나의 블록들 — 시작 화면(start), 객체 화면(object — 0.12.0) (판 2, 0.11.0) | 아니오 |
| form | action, path, values, changed, context | 동작 하나의 폼 — 칸·값·오류·미리보기·만들 수 있는지·단추 글 (판 2, 0.11.0) | 아니오 |
| objects | path | 사이드바의 객체 목록 — 묶음마다 이름·종류·아이콘·한 줄 설명·낡음·접어 둘지 (0.12.0), 지문(digest)과 되돌릴 일(undo · redo · undo_why — 0.13.0), 낡은 결과(stale)와 머리의 조각(parts — 0.14.0) | 아니오 |
| verbs | path, names | 고른 이름들로 할 수 있는 일 — 오른쪽 메뉴의 항목(이름표·갈래·도움말·명령 줄·누르면 할 명령) (0.12.0) | 아니오 |
| line | path, text, dry, charts, revision, readonly | 빠른 실행 줄 한 줄을 동작 하나로 읽어 run 처럼 한다. dry 면 읽은 명령만, `?` 면 칠 수 있는 꼴, `? 동작` 이면 그 동작의 설명서 (0.12.0), readonly 면 파일을 고치는 줄은 거절 (0.13.0) | 동작에 따라 |
| complete | path, text, cursor, history | 명령 줄의 제안 — 지금 치는 낱말에 맞는 이름들, 흐린 글자와 받으면 바꿀 곳, 지금 칠 것의 설명 (0.12.0) | 아니오 |
| history | path, limit | 이 파일의 한 일로 된 명령 기록 — 명령 · 누가 · 언제 · 결과 한 줄, 새것 먼저 (0.12.0), 되돌려 둔 줄은 undone 과 함께 (0.13.0) | 아니오 |
| undo · redo | path, revision | 마지막으로 고친 명령 하나를 되돌린다 · 되돌린 것을 다시 한다 — run 과 같은 답에 undone(redone) (0.13.0) | 그 파일 |
| cancel | id | 그 id 의 요청을 멈춘다 — 멈추는 중(stopping)인지, 이미 끝났거나 없는지(none) (0.13.0) | 아니오 |
| values | path, names, start, count | 값 격자 — 시리즈 값을 구간으로, 고칠 수 있는지와 까닭, 지문 (0.13.0) | 아니오 |

- **run 의 동작**은 명령줄의 파일 동작과 같은 등록 하나에서 온다. 그래서 `equion 파일.equion 동작` 으로 칠 수 있는 것만 받고, 응답의 `command` 를 터미널에 그대로 치면 같은 일을 한다.
- **run 의 values**(판 2): 폼의 값을 그대로 보내면 equion 이 인자로 바꾼다. 꼭 적을 칸이 비면 `input` 으로 어느 칸인지 알린다. path 없이 보내면 프로젝트 동작(지금은 새 파일 `new`)이다.
- **revision**: 폼을 채울 때 본 파일의 고친 차례. 그사이 터미널의 Claude 가 파일을 고쳤으면 아무것도 바꾸지 않고 `conflict` 로 알린다. 주지 않으면 지금 파일에 한다.
- **charts**: 기본은 차트 블록(vega-lite)을 넣는다. 차트에는 색을 적지 않으므로 Lectern 이 고른 색 조합으로 그려진다.
- **new** 는 이미 있는 파일을 덮지 않고, 없는 폴더에는 만들지 않는다. 판 2 의 새 파일 폼으로 만들 때도 같다.

## 4. 판 2 — 화면을 자료로

판 2 에서는 무엇을 보일지를 equion 이 정하고, 어떻게 그릴지를 화면이 정한다. 화면은 hello 에 그릴 줄 아는 낱말을 보내고, equion 은 그 안의 낱말만 쓴다.

표 2. 화면 낱말

| 묶음 | 낱말 |
|---|---|
| blocks | md · form · list · buttons |
| fields | text · textarea · number · check · select · cards · buttons · project-file · project-folder · period |
| commands | open · form · run · view · docs · ask · object · grid |
| features | suggest · suffix · more · sections · preview · live · notice · objects · multi · verbs · object-screen · quickline · preview-chart · row-fields · facts |
| icons | equation · model · note · chart · table · other · series · group · scenario |

- **블록**: `md` 는 Lectern 문서 조각, `form` 은 그 자리에 동작의 폼(form 요청으로 받는다), `list` 는 누르면 명령을 하는 줄들(비었을 때의 글 `empty`), `buttons` 는 단추들(`primary` 하나를 두드러지게, 아래 `note`).
- **칸**: 모든 칸은 `name`·`label`·`kind`·`value` 를 갖고, 필요하면 `required`·`help`·`placeholder`·`choices`(value·label·desc)·`section`(절 이름)·`more`(더 보기에 접기)·`suffix`(칸 옆에 고정할 글)·`suggest`(이름 후보)·`accept`(project-file 의 확장자)·`empty`(고를 파일이 없을 때의 안내)·`error` 를 붙인다.
- **project-file · project-folder**: 화면이 프로젝트의 파일과 폴더를 목록으로 보인다. 값은 프로젝트 안의 상대 경로이고, equion 이 폴더 안인지 다시 본다.
- **명령**: 단추와 목록의 `do` 는 `{"open": 경로}` · `{"form": 동작, "values": …}` · `{"run": 동작, "values": …}` · `{"view": 이름}` · `{"docs": "follow-01-quarterly.md"}` · `{"ask": 요청 글}` 가운데 하나다. ask 는 터미널에 글을 넣기만 하고 Enter 는 누르지 않는다.

폼 하나는 이런 꼴이다(빈 파일을 고른 새 파일 폼, 줄임).

```json
{"action": "new", "scope": "project", "title": "새 작업 파일",
 "fields": [{"name": "source", "kind": "cards", "live": true, "section": "1. 무엇으로 시작할까요", "value": "empty", "choices": […]},
            {"name": "freq", "kind": "buttons", "live": true, "section": "2. 주기와 기간", "value": "Q", "choices": […]},
            {"name": "name", "kind": "text", "suffix": ".equion", "live": true, "section": "3. 확인하고 만들기", "value": "모형"}, …],
 "values": {"source": "empty", "freq": "Q", "start": "2000Q1", "end": "2030Q4", "name": "모형", "_auto": "모형", "folder": ""},
 "errors": {}, "preview": {"md": "분기 2000Q1~2030Q4 · 124기 · 시리즈 없음 …", "before": "name"},
 "ready": true, "why": null, "submit": "모형.equion 만들기"}
```

- **살아 있는 칸(live)**: 값이 바뀌면 화면이 `form` 을 다시 부른다(`changed` 에 그 칸 이름). equion 은 처음 값·이름·미리보기·오류를 새로 채워 돌려준다.
- **values 는 그대로 돌려보낸다**: 칸이 없는 값(`_auto` 처럼 equion 이 기억할 것)도 화면은 다음 요청에 그대로 보낸다.
- **ready · why · submit**: 만들 수 없으면 `ready` 가 거짓이고 `why` 가 까닭이다. 단추 글은 `submit` 대로 쓴다.
- **preview**: `md` 와 읽지 못했을 때의 `bad`, 단추들 `actions`(예: 'Claude 에게 맡기기'), 어느 칸 앞에 둘지 `before`.
- **요청 글(prompts)**: 'Claude 에게 맡기기' 의 글을 equion 이 준다 — `start` · `file`(`{path}` 를 채운다) · `object`(`{path}` · `{name}`).
- **알림(notice)**: 새 파일을 만든 run 의 응답에 `{"text", "label", "do"}` — 예제로 만들면 '따라하기 1 열기'.
- **대체 낱말**: 화면이 알리지 않은 낱말은 쓰지 않는다. cards·buttons 는 select 로, project-file·project-folder·period 는 text 로 바꿔 보내고, 모르는 블록은 md 로 보낸다. 낱말을 알리지 않은 화면에는 기본 낱말(md·form, text·textarea·number·check·select, open·form·run)만 쓴다.

### 4.1 객체 중심 (0.12.0)

사이드바에서 시리즈·그룹·식·모형을 고르고, 오른쪽 메뉴나 객체 화면에서 그것으로 할 일을 고르는 화면이다. 무엇을 고를 수 있고 고른 것으로 무엇을 할 수 있는지는 모두 equion 이 준다. 화면은 목록·여럿 고르기·메뉴·화면을 그리기만 한다. 낱말 다섯이 이 흐름을 맡는다.

표 3. 객체 중심의 낱말

| 낱말 | 화면이 할 일 | 쓰는 요청 |
|---|---|---|
| objects | 파일을 펼치면 묶음별 객체 목록(접힌 묶음은 접어서, 위에 찾기 칸) | objects |
| multi | 한 파일 안에서 Ctrl·Shift 로 여럿 고르기 | — |
| verbs | 고른 것 위에서 오른쪽 단추를 누르면 메뉴(갈래 '보기'·'할 일'로 나눠) | verbs |
| object-screen | 고른 것을 누르면 메인에 객체 화면 | screen(name object) |
| quickline | 파일을 연 Equion 메인 화면 맨 아래에 화면 너비의 명령 줄 — 대상은 그 화면의 파일, 위에 미리보기 · 설명 줄, 흐린 글자와 제안 목록, ↑·↓ 와 기록 창 | line · complete · history |

- **objects 의 응답**: `{"path", "title", "revision", "head", "select", "sections": [{"kind", "label", "tip", "count", "folded", "items": [{"name", "label"?, "kind", "icon", "info", "stale"?}]}]}`. 묶음은 시리즈 · 풀이 결과 · 그룹 · 식 · 시스템 · VAR · VECM · 모형 · 시나리오 · 그래프 · 표 · 메모 차례다. 이름표 `label` 은 영어(Series · Results · Group · Equation · System · VAR · VECM · Model · Scenario · Graph · Table · Text)이고 `tip` 은 그 뜻을 적은 우리말 한 줄이다(0.15.0 — 그 전에는 우리말 이름표이고 `tip` 이 없었다). 무엇인지 가를 때는 `label` 이 아니라 `kind` 를 본다. 풀이 결과와 30개가 넘는 시리즈는 접어 둔다(`folded`). 시나리오의 이름은 `모형:시나리오` 꼴이고, 보일 글은 `label` 이다.
- **verbs 의 응답**: `{"names", "kinds", "items": [{"id", "label", "group", "tip", "command", "changes", "form", "default", "do"}], "message"}`. `do` 는 판 2 의 명령(`{"form": 동작, "values": …}` 이나 `{"run": 동작, "values": …}`)이다. `form` 이 참이면 폼을 열어 선택지를 고르게 하고, 거짓이면 바로 한다. 같은 종류끼리 고르지 않아 할 일이 없으면 `items` 는 비고 `message` 에 까닭이 있다. 시리즈와 그룹은 함께 고를 수 있다(그룹은 구성원으로 센다).
- **객체 화면**: `screen` 에 `{"name": "object", "context": {"path": …, "names": […]}}`. 블록은 머리(md) · '보기' 단추 · '할 일' 단추 · 첫 보기(`id` 가 `view` 인 md) 차례다. 단추에 `"into": "view"` 가 있으면 run 의 결과 md 를 그 자리에 바꿔 넣는다. 없으면(폼을 여는 것·파일을 고치는 것) 보통의 run·form 처럼 한다. names 가 비면 파일 전체의 화면이다.
- **line**: 친 글은 `equion 파일.equion` 뒤에 칠 명령 그대로다. 줄이기는 셋뿐이다 — `이름 = 식`(genr), `ls·tsls·nls·gmm·liml·wls 이름 식`(est — 이름을 빼면 `eq_목표변수`), 따옴표 없이 친 마지막 식·글. 응답은 run 과 같고 `line` 에 친 글이 붙는다. `dry` 면 `{"action", "command", "changes", "label"}` 만, `?` 면 `{"help": true, "md"}` 다. 틀린 줄은 `input` 으로 까닭과 꼴을 알린다. hello 의 `quick.placeholder` 를 입력 칸의 안내 글로 쓴다. `? est` · `est ?` · `help granger` 는 동작 · 분석 하나의 설명서(`{"help": true, "topic", "md"}` — 꼴 · 자리 · 선택지 표 · 예)다.
- **complete 의 응답**: `{"text", "cursor", "state", "items": [{"label", "insert", "kind", "detail"}], "token": {"from", "to", "text"}, "ghost", "accept": {"from", "to", "text"}, "ghost_from"?, "hint"}`. `items` 는 지금 치는 낱말(`token`)에 맞는 것 — 첫 낱말이면 동작 · 줄이기 · 시리즈, 식 안이면 시리즈 · 그룹 · 함수(`dlog(` · `@pc(` …), 자리마다 그 종류(wald 는 식, solve 는 모형, `--scenario` 는 그 모형의 시나리오, 경로는 폴더 안의 자료 파일), `--` 뒤면 그 동작의 선택지, 고를 값이 있는 선택지 뒤면 그 값, 기간 자리면 자료 · 표본의 처음과 끝(해를 치면 그 해의 분기 · 달). 빈 줄이면 기록(`kind` history). `ghost` 는 커서 뒤에 흐리게 이을 글이고 받으면 `accept` 의 범위를 그 글로 바꾼다 — 앞서 친 줄(화면이 보낸 `history` 먼저, 그다음 파일의 한 일)이 지금 글로 시작하면 그 줄의 나머지(`ghost_from` 이 history), 아니면 첫 제안의 나머지다. `hint` 는 `{"action", "label", "help", "usage", "parts": [{"text", "kind", "current"}], "now": {"name", "help"}, "example", "changes"}` — 지금 동작의 꼴과 지금 칠 칸, 모르는 명령이면 `{"error"}`. 파일이 그대로면 다시 읽지 않으므로 칠 때마다 불러도 된다.
- **history 의 응답**: `{"path", "items": [{"cmd", "who", "at", "summary"}]}` — 보기만 한 명령(show · an)은 파일에 남지 않으므로 화면이 따로 기억한다(complete 의 `history`).
- **요청 글 objects**: 고른 것을 'Claude 에게 맡기기' 할 때 — `{path}` · `{names}`(띄어 쓴 이름들). Claude 는 `equion 파일 verbs 이름…` 으로 같은 메뉴를 명령과 함께 본다.

- **objects 의 stale · parts**(0.14.0): `stale` 은 낡은 결과의 목록 `[{"object", "kind": "equation" · "system" · "var" · "vecm" · "solution" 가운데 하나, "scenario"?, "detail"}]` 이고 없으면 빈 목록이다(시스템 · VAR · VECM 은 0.15.0). `parts` 는 `head` 를 나눈 조각 `[{"text", "tip"?, "do"?}]` 이다 — 이으면(` · `) `head` 이고, `do` 가 있는 조각은 누르면 그 폼을 연다(지금은 표본). 화면은 조각의 말을 읽지 않는다.
- **다시 계산**(0.14.0)은 요청이 아니라 파일 동작 `refresh` 다. 낡은 것이 있을 때만 `verbs` 에 나온다 — 파일 전체는 `file.refresh`(이름표에 수), 고른 것은 낡은 이름만 `names` 에 담긴다. 답의 `data` 는 아래와 같고, 다시 한 것이 없으면 `changed` 가 거짓이다. 진행 줄은 `다시 계산 — 이름`.

```json
{"done": [{"object": "eq_i", "kind": "equation", "method": "OLS", "n_obs": [178, 178], "r_squared": [0.0473, 0.0454],
           "largest": {"name": "d(RL(-1))", "before": 0.0146, "after": 0.0111, "se": 0.0057}},
          {"object": "nara", "kind": "solution", "scenario": "baseline", "forecast": false, "start": "2005Q1", "end": "2019Q4",
           "counts": {"ok": 60, "partial": 0, "fallback": 0, "failed": 0},
           "largest": {"name": "I", "period": "2012Q4", "before": 189.34, "after": 190.86, "pct": 0.8}}],
 "failed": [{"object": "eq_v", "kind": "equation", "why": "…"}], "left": [], "series": [{"name": "YD", "expr": "YD = Y - G", "n": 1, "first": "2001Q2", "last": "2001Q2"}], "made": []}
```

- `done` 의 시스템 · VAR · VECM(0.15.0): `kind` 가 그 종류이고 `n_obs` · `largest` 는 식과 같으며, `equations` 에 새 계수를 받은 모형 속의 식 이름이 온다.
- **속성 폼**(0.15.0): 동작 `meta` 의 폼은 지금 값이 채워져 온다(시리즈 하나면 이름 `o:rename` · `o:desc` · `o:unit` · `o:source` · `o:agg` · `o:notes`, 여럿이면 단위 · 출처 · 집계 방식). 칸이 없는 값 `h:who` · `h:was` 는 폼을 채운 때의 것이다. 화면은 받은 대로 돌려보낸다 — 이것과 달라진 칸만 명령이 되므로, 폼을 연 사이에 다른 쪽이 고친 칸을 덮지 않는다. 이름을 바꾸면 답의 `data.renamed` 에 짝이 온다. 새 낱말은 쓰지 않는다.
- **앞글을 이름-값 짝으로**(facts — 0.14.1): 화면이 features 에 `facts` 를 알리면, 앞글(제목과 첫 h2 사이의 문단)을 짝으로 나눈 것이 md 옆에 온다. run · line 의 답과 객체 화면의 보기 블록(id `view`)에 있다. 화면은 앞글 대신 이 짝들을 보인다. md 는 그대로이므로 보고서에는 앞글이 나간다.

```json
"facts": [{"label": "목표변수", "value": "dlog(CP)", "code": true}, {"label": "방법", "value": "OLS"}, {"label": "표본", "value": "1980Q3~2024Q4"},
          {"label": "표준오차", "value": "HAC"}, {"label": "식", "value": "dlog(CP) c dlog(Y) dlog(CP(-1))", "code": true},
          {"label": "상태", "value": "낡음 — 추정 뒤 식이나 자료가 바뀌었습니다(다시 추정하면 맞습니다)"}]
```

  - `value` 는 보일 글 그대로다(Markdown 이 아니다). `code` 가 참이면 식이나 이름이라 고정폭으로 보인다. 이름표와 차례는 결과마다 다르고 화면은 그 말을 읽지 않는다.
  - 앞글이 말하는 것은 짝에 모두 있다. 낡음과 풀지 못한 기간의 수도 짝으로 온다. 칸이 없으면 짝이 없는 결과이니 앞글을 보인다. 빈 목록이면 창의 머리가 이미 다 말한 것이라 앞글도 보이지 않는다.
  - 객체 화면의 보기 블록에서는 머리가 말한 것을 뺀다(시리즈의 개요는 빈 목록, 그룹은 표본만). 그 창의 보기 단추를 run 으로 부를 때 `context` 에 `{"names": [창의 이름]}` 을 주면 같은 규칙으로 온다. 주지 않으면 짝이 모두 온다.
- **이름 바꾸기**(`rename`)의 `data.renamed` 는 `[[옛 이름, 새 이름], …]` 이다 — 풀이 결과 시리즈까지. 화면은 이것으로 열린 창과 고른 것을 옮긴다. 그 일을 되돌리거나 다시 할 때도 같은 칸이 온다(되돌리면 거꾸로).
- **견주기**(`compare`)의 폼은 칸 하나(select)이고 고를 것은 이 파일을 뺀 폴더 안의 작업 파일이다. 폴더 밖의 경로는 `denied`.

이 낱말을 모르는 화면(Lectern 0.136 까지)은 새 요청을 쓰지 않으므로 그대로다. 객체 화면의 단추는 buttons 를 모르면 md 로 간다.

### 4.2 값 격자와 지문 (0.13.0)

시리즈의 값을 표로 읽고 칸 여럿을 한 번에 고친다. 읽기는 요청 `values`, 고치기는 파일 동작 `edit` 이다. 고치기가 요청이 아니라 동작이라 명령 한 줄로 남고, 터미널에서도 같은 일을 하고, 고친 차례의 충돌도 다른 동작과 같게 본다.

읽기. `start` 는 0 부터 세는 줄 번호이고 음수면 끝에서 센다(`-40` 은 끝 40기). `count` 를 빼면 끝까지다. 한 번에 5만 칸 · 200열까지라 돌려준 `count` 와 `columns_total` 을 본다.

```json
{"id": 7, "op": "values", "args": {"path": "나라.equion", "names": ["g1", "YD", "CP_0"], "start": -2}}
```

```json
{"path": "나라.equion", "revision": 8, "freq": "Q", "total": 180, "start": 178, "count": 2, "sample": [20, 159],
 "periods": ["2024Q3", "2024Q4"],
 "columns": [
   {"name": "CP", "kind": "series", "editable": true, "unit": "가상 단위(2015년 Y = 1,000)", "desc": "실질 민간소비 — 연율", "values_digest": "1-00d5e4291a604ded", "values": [857.772, 866.244]},
   {"name": "dlog(Y)", "kind": "expr", "editable": false, "why": "식으로 계산해 보이는 값입니다 — 고치려면 식에 든 시리즈를 고치세요", "unit": null, "desc": null, "values_digest": "1-287a11eb45590374", "values": [0.009303140519989483, 0.00548714422814367]},
   {"name": "YD", "kind": "series", "editable": true, "made": "YD = Y - G", "note": "식으로 만든 적이 있는 시리즈입니다(YD = Y - G) — 그 식을 다시 하면 여기서 고친 값은 덮입니다", "unit": null, "desc": null, "values_digest": "1-6cd9b803da339cba", "values": [null, null]},
   {"name": "CP_0", "kind": "result", "editable": false, "why": "풀이 결과입니다(모델 nara·시나리오 baseline(_0)) — 다시 풀면 바뀝니다. …", "unit": null, "desc": null, "values_digest": "1-7a43cc8adcfb76f4", "values": [null, null]}],
 "columns_total": 4, "missing": [], "ahead": ["2025Q1", "2025Q2", "…"], "limits": {"edit": 1000, "columns": 200}}
```

- **values**: 반올림하지 않은 수. 결측은 null, 로그 0 처럼 무한인 값은 글 `"-Infinity"` · `"Infinity"` 다(파일 형식과 같다).
- **names**: 시리즈 · 그룹 · 식. 그룹은 구성원으로 펴고, 같은 시리즈는 한 번만 싣는다. 비우면 파일의 시리즈 모두(풀이 결과는 빼고).
- **missing · unknown**: 파일에 없는 이름은 `missing` 에 담고 나머지를 준다. 모두 없어도 `columns` 가 빈 정상 답이다. `unknown` 은 같은 이름마다 `{"name": "D1", "new": true}` 또는 `{"name": "더미", "new": false, "why": "시리즈 이름은 영문자나 밑줄로 시작하고 …"}` 로, 그 이름으로 새 시리즈를 만들 수 있는지와 안 되는 까닭이다. 값을 치기 전에 이름을 가리는 데 쓴다.
- **editable · why · made · note**: 풀이 결과와 식은 고칠 수 없고 `why` 가 까닭이다. 식으로 만든 시리즈(genr)는 파일에 값으로만 있으므로 고칠 수 있다. 그 식을 다시 하면 덮인다는 것을 `note` 로 알린다.
- **sample**: 표본의 처음과 끝 줄 번호. 표본 밖의 칸도 고칠 수 있다 — 표본은 추정과 풀이의 구간일 뿐이다.
- **ahead**: 파일의 끝까지 읽었을 때 그다음 기간들(10년 치). 격자의 아래에 빈 줄로 보이고, 거기에 적으면 `extend` 와 함께 보낸다.

고치기. 칸은 `{name, period, value}` 이고 값은 수 · null · 친 글 그대로다. 글은 equion 이 읽는다 — 빈 글과 NA 는 결측, 천 단위 쉼표(`1,234.5`)는 뗀다.

```json
{"id": 8, "op": "run", "args": {"path": "나라.equion", "action": "edit", "revision": 8, "opts": {"extend": false},
  "args": {"cells": [{"name": "CP", "period": "2019Q3", "value": 750.25}, {"name": "CP", "period": "2019Q4", "value": "1,234.5"}, {"name": "G", "period": "2019Q4", "value": null}]}}}
```

```json
{"changed": true, "revision": 9, "command": "edit 'CP=750.25 1234.5@2019Q3' G=NA@2019Q4", "summary": "CP 2칸 · G 1칸 — 2019Q3~2019Q4",
 "data": {"cells": 3, "given": 3, "series": ["CP", "G"], "created": [], "extended": null, "revision": 9,
          "changes": [{"name": "CP", "period": "2019Q3", "old": 746.467, "new": 750.25}, "…"],
          "stale": [{"object": "eq_cp", "kind": "equation", "detail": "eq_cp: 추정한 뒤 식이나 자료가 바뀌었습니다 — 다시 추정하면 맞습니다"}]},
 "md": "# 값 고치기 — 나라.equion …", "outline": {"…": "…"}}
```

- **모두 아니면 전무**: 칸 하나라도 틀리면 아무것도 고치지 않고 `input` 으로 알린다. 응답의 `cells` 에 틀린 칸마다 `{"index", "name", "period", "why"}` 가 있다(index 는 보낸 목록의 자리).
- **extend · new**: 파일 끝 뒤의 기간은 `extend` 를 줄 때만 받는다(한 번에 10년까지, 다른 시리즈의 새 기간은 결측, 표본은 그대로). 없는 시리즈는 `new` 를 줄 때만 만든다. 파일의 처음보다 앞은 받지 않는다.
- **한도**: 한 번에 1,000칸. 명령 한 줄이 Windows 명령줄에 들어가야 다시 돌릴 수 있기 때문이다.
- **stale**: 이 고침으로 새로 낡은 결과. 몰래 다시 계산하지 않는다.
- **값이 그대로면** `changed` 가 거짓이고 고친 차례도 한 일도 그대로다.
- **conflict 뒤에**: `values` 를 다시 읽어 고친 열의 `values_digest` 가 앞과 같으면 다른 것(메모 · 식)만 바뀐 것이다. 새 `revision` 으로 그대로 다시 보내면 된다. 다르면 사람에게 보인다.

지문은 둘이고 묻는 것이 다르다. 앞의 숫자와 `-` 는 지문을 만드는 법의 판이라, 그것이 다르면 견줄 수 없는 것으로 본다. 나머지 꼴에는 기대지 않는다.

표 4. 지문

| 칸 | 어디에 | 같으면 | 달라지는 때 |
|---|---|---|---|
| values_digest | values 의 열 | 값과 기간이 같다 | 값이나 기간이 바뀔 때만 |
| digest | objects 의 항목 | 그 객체의 보기가 모두 같다 — 다시 볼 필요가 없다 | 값 · 설명 · 식 · 계수 · 가리키는 시리즈와 객체 · 표본 · 낡음 표시 가운데 하나라도 바뀔 때 |

- `digest` 가 다르면 '달라졌을 수 있다' 이다. 다시 보아 견준다. `an corr Y CP` 처럼 여럿을 보는 보기는 그 이름들의 지문을 모두 견준다.
- '낡음'(`stale` — 결과가 지금 자료보다 옛것)과는 다른 물음이다. 고친 차례(`revision`)로 견주지 않는다 — 다른 객체를 고쳐도 오르고, 값을 되돌리면 지문은 되돌아오지만 차례는 커진다.

같은 표를 다시 보는 길. 고치는 동작의 응답에 `view` 가 있으면 그 보기 명령이 같은 표를 낸다(추정은 `show eq_cp`, 풀이와 전망은 `solution nara --scenario s1`). 문서에 적힌 명령처럼 믿을 수 없는 줄은 `line` 에 `"readonly": true` 를 붙여 한 번에 본다 — 파일을 고치는 줄이면 하지 않고 `denied` 다.

할 일 '값 고치기' 의 `do` 는 명령 낱말 `grid` 를 아는 화면에 `{"grid": ["Y", "CP"]}` 를 준다(그 이름들로 격자를 연다). 모르는 화면에는 폼(`{"form": "edit", …}`)이다. 아무것도 고르지 않은 파일의 할 일에서는 `{"grid": []}` 이고 시리즈 모두를 연다. 시리즈가 없는 새 파일에서도 같다.

### 4.3 차트 고치기 (0.13.0)

새 요청은 없다. 그래프 객체의 모양은 동작 `graph` 의 폼으로 읽고 고친다. 할 일 '차트 고치기'(그래프)와 '그래프로 저장'(시리즈)이 `{"form": "graph", "values": {"a:name": "g_y"}}` 를 준다.

```json
{"id": 9, "op": "form", "args": {"path": "나라.equion", "action": "graph", "context": {"name": "g_y"}}}
```

```json
{"action": "graph", "title": "차트 고치기", "ready": true, "submit": "저장 — 그래프 g_y",
 "values": {"a:name": "g_y", "a:series": "Y CP R", "o:transform": "yoy", "s:R:axis": "right", "s:R:transform": "level", "h:from": "g_y", "h:base": "g_y:1-01fe19d423b2b064"},
 "preview": {"kind": "chart", "before": "a:name", "md": "그림 1. g_y\n\n```vega-lite\n{…}\n```"},
 "fields": [
   {"name": "a:name", "label": "이름", "kind": "text", "value": "g_y", "required": true, "live": true, "help": "이 이름으로 파일에 둡니다 — 이름을 바꾸면 새 그래프로 저장합니다"},
   {"name": "o:kind", "label": "모양", "kind": "select", "live": true, "choices": [{"value": "", "label": "자동 — 선"}, {"value": "bar", "label": "막대"}, "…"]},
   {"name": "o:yrange", "label": "범위", "kind": "text", "live": true, "placeholder": "자동 — -8.538:16.86", "section": "왼쪽 축", "row": true},
   {"name": "s:R:axis", "label": "축", "kind": "select", "value": "right", "live": true, "section": "R", "row": true, "choices": [{"value": "", "label": "자동 — 왼쪽"}, "…"]}, "…"]}
```

- **자동과 정한 것**: 값이 없는 칸이 자동이다. 그때의 값은 고를 것의 첫 줄이나 `placeholder` 의 '자동 — …' 에 있다. 비우면 자동으로 돌아간다.
- **칸은 equion 이 정한다**: 시리즈마다 축 · 모양 · 값 세 칸이고 `section` 이 그 시리즈다. 오른쪽 축의 칸은 그 축을 쓰는 시리즈가 있을 때만 나온다. `"row": true` 는 그 section 의 칸을 한 줄에 놓으라는 표시다(features 의 `row-fields` 를 알린 화면에만).
- **미리보기**: 폼을 지금 칸의 값으로 다시 물으면 그 값으로 그린 차트가 `preview.md` 에 온다. 파일은 고치지 않는다. 같은 값이면 글자까지 같고, 저장한 뒤 `show` 가 내는 차트와도 같다. features 의 `preview-chart` 를 알리지 않은 화면에는 모양을 적은 한 문장이다. 값이 틀리면 `bad` 가 참이고 `md` 는 까닭 글뿐이며, 그 칸에 `error` 가 있다.
- **h:from · h:base**: 칸이 없는 값이다. 화면은 받은 대로 돌려보낸다. `h:base` 는 그 이름의 그래프가 그때 어떤 모양이었는지의 지문이다. 다시 물을 때 그사이 바뀌었으면 `preview.md` 의 앞에 무엇이 바꿨는지 한 문장이, `preview.actions` 에 '지금 모양으로 다시 열기' 가 오고, `h:base` 는 새 지문이 된다. 알린 뒤에는 저장된다. 알리기 전에 저장하면 `conflict` 다. 저장한 뒤 폼을 이어 쓰려면 `h:base` 를 빼고 다시 묻는다 — 지금 지문이 채워진다. 다시 묻기 전에 있는 다른 그래프의 이름으로 저장해도 그렇다.
- **저장**: `run` 에 `values` 를 그대로 준다. 응답의 `command` 는 `graph g_y Y CP R --transform yoy --set 'R=right level'` 같은 한 줄이고, `data.look` 은 정한 것만 담는다.

차트의 글은 vega-lite 한 블록이고 색을 적지 않는다. 월 자료처럼 글자 차례와 시간의 차례가 다르면 가로축에 `"sort": null` 이 있다.

### 4.4 되돌리기 (0.13.0)

파일 동작 하나가 되돌리기 한 번이다. 누가 했는지(화면 · 터미널 · Claude)는 가리지 않는다. 앞 내용은 equion 이 사용자 폴더에 두므로([파일 형식](formats.md#equion-파일--한-분석을-글-파일-하나에)) 화면은 요청만 하면 된다.

```json
{"undo": {"cmd": "est eq_c dlog(CP) c dlog(Y)", "who": "claude", "at": "2026-12-22T19:31:05+09:00", "summary": "OLS · 표본 1980Q2~2024Q4"}, "redo": null, "undo_why": null}
```

- **objects 의 세 칸**: `undo` 는 되돌릴 일, `redo` 는 다시 할 일이고 없으면 null 이다. `undo_why` 는 있어야 할 것을 되돌리지 못할 때의 까닭 한 문장이다. 파일이 equion 밖에서 바뀌었을 때 온다. 새 파일 · 옮긴 파일 · 복사한 파일은 셋 다 null 이다.
- **누가**: `who` 가 화면이 아니면(`claude` · `terminal`) 되돌리기 전에 사람에게 묻는 것이 좋다.
- **undo · redo 의 답**: run 과 같다(`changed` · `revision` · `command` · `summary` · `outline`, `data.stale`). `undone`(redo 면 `redone`)에 그 일이 온다. `data.renamed` 는 이 일로 이름이 바뀐 것 `[[방금까지의 이름, 지금 이름], …]` 이고, 이름을 바꾼 일이 아니면 빈 목록이다(0.14.0). 고친 차례는 언제나 하나 올라간다. 본 판이 다르거나 파일이 밖에서 바뀌었으면 `conflict`, 되돌릴 것이 없으면 `input` 이고 파일은 그대로다.
- **history**: 되돌려 둔 일이 맨 앞에 `"undone": true` 로 온다. 나머지는 지금 파일의 한 일 전부이고(`limit` 은 여기에만 센다) 그 칸이 없다. 같은 일이면 `cmd` 와 `at` 이 objects 의 것과 글자까지 같다. 되돌린 뒤 새로 고치면 `redo` 는 null 이 되고 그 줄들도 없어진다.
- **명령 줄**: `undo` · `redo` 는 파일의 동작이기도 하다(`equion 파일.equion undo`). readonly 인 line 에서는 `denied` 다. 그 자체는 한 일에 남지 않는다.
- **시험할 때**: 환경 변수 `EQUION_UNDO_DIR` 로 임시 폴더를 주거나 `EQUION_UNDO=0` 으로 끈다.

## 5. 판 3 — 진행과 멈춤

모형을 오래 풀거나 확률적 모의를 할 때 어디까지 왔는지 보이고, 화면에서 멈출 수 있게 한다(0.13.0). 판 2 와 다른 점은 응답에 앞서 진행 줄이 올 수 있다는 것 하나다.

```text
→ {"id": 7, "op": "line", "args": {"path": "나라.equion", "text": "an stochastic m1 --var Y --reps 5000"}}
← {"id": 7, "progress": {"text": "확률적 모의 — 213번째", "done": 212, "total": 5000}}
← {"id": 7, "progress": {"text": "확률적 모의 — 356번째", "done": 355, "total": 5000}}
→ {"id": 8, "op": "cancel", "args": {"id": 7}}
← {"id": 8, "ok": true, "result": {"id": 7, "state": "stopping"}, "seconds": 0.0, "said": ""}
← {"id": 7, "ok": false, "error": "멈췄습니다 — 파일은 그대로입니다", "kind": "cancelled", "seconds": 3.1, "said": ""}
```

- **progress**: 사람이 읽을 한 줄 `text`(`모형 풀이 — 2012Q4`), 끝낸 수 `done`, 전체 `total`(모르면 null). 0.5초 안에 끝나는 일에는 오지 않고, 그 뒤로는 1초에 네 번을 넘지 않는다. 한 요청에서 다음 계산으로 넘어가면(기준선 다음에 시나리오) `done` 이 0 으로 돌아갈 수 있다. 되풀이가 없는 일(식 하나의 추정 · 큰 파일 읽기)은 오래 걸려도 오지 않는다.
- **누구에게**: hello 에서 판 3 을 말한 화면에만 보낸다. 판 1 · 2 의 화면은 요청마다 한 줄만 받는다.
- **cancel**: 차례를 기다리지 않고 바로 답한다. `stopping` 이면 그 요청의 답이 kind `cancelled` 로 뒤따른다. 아직 시작하지 않은 요청도 멈출 수 있다. 멈추기 전에 계산이 끝났으면 보통의 답이 온다. 그러니 화면은 언제나 그 요청의 답을 기다린다.
- **파일**: 고치는 일은 계산이 끝난 뒤에 쓰기 시작하고, 쓰기 시작한 뒤에는 멈추지 않는다. `cancelled` 로 답했으면 파일은 그대로다. 같은 프로세스를 계속 쓰면 된다.
- **멈추는 때**: 기간이나 되풀이가 바뀔 때 본다. 식 하나를 추정하거나 큰 파일을 읽는 동안에는 그 일이 끝난 뒤에 멈춘다.
- **입력이 닫히면**: 받아 둔 요청을 마저 하고 끝난다. 바로 끝내려면 하던 일을 `cancel` 한 뒤 닫는다.

## 6. 오류의 종류

표 5. 오류의 kind

| kind | 뜻 | 화면이 할 일 |
|---|---|---|
| input | 입력이 틀렸다 — 없는 이름, 틀린 식, 모르는 인자, 꼭 적을 칸이 빔, 깨진 파일, 읽기 전용. 값 고치기면 틀린 칸의 자리(cells) | 글을 보이고 폼을 고치게 한다 |
| denied | 받지 않는 요청 — 폴더 밖·숨김 경로, 모르는 요청·동작, readonly 인데 파일을 고치는 줄 | 글을 보인다(화면의 잘못이므로 드물다) |
| conflict | 본 판이 낡았다 | 파일을 다시 읽고 다시 고르게 한다 |
| cancelled | `cancel` 로 멈췄다 — 파일은 그대로 (0.13.0) | 멈췄다고 알린다. 다시 시킬 수 있다 |
| busy | 다른 프로그램이 같은 파일을 고치는 중 | 잠시 뒤 다시 하게 한다 |
| internal | 예상 못 한 오류 — detail 에 자세한 내용 | 글과 자세한 내용을 보인다. 프로세스는 살아 있다 |

## 7. 지키는 것

- **폴더 안만**: 경로는 글자로 먼저 본 뒤(드라이브 글자·`\\서버` 경로·`..`·숨김 이름은 바로 거절) 실제 경로로 다시 본다. 링크·정션으로 폴더 밖을 가리켜도 거절한다. Windows 의 숨김·시스템 속성이 붙은 경로도 받지 않는다. 폼의 경로 칸과 문맥(context 의 folder)도 같다.
- **등록된 것만**: 요청은 위 스무 가지와 bye 뿐이고, run 과 line 은 등록된 동작만 받는다. 식은 방정식 파서의 허용 목록을 통과해야 계산된다. 빠른 실행 줄은 equion 의 명령만 읽는다 — 다른 프로그램의 명령 문법은 받지 않는다.
- **Python 을 돌리지 않는다**: 스크립트의 Python 단계와 노트의 Python 블록은 건너뛴다(EQUION_NO_PYTHON). 그런 일은 터미널에서 한다.
- **바깥에 요청하지 않는다**: 인터넷에 닿는 동작이 없다.
- **함께 쓰기**: 고치는 동작은 파일의 자물쇠 안에서 읽고, 고치고, 한 일을 적고, 쓴다. 터미널의 명령과 한꺼번에 고쳐도 둘 다 남는다.

## 8. 판이 맞는지

화면은 hello 에 자기가 바라는 규약 판(과 판 2 면 낱말)을 보내고, equion 은 아는 판이면 그 판으로 정해 `protocol` 로 돌려준다. equion 0.13 은 판 1 · 2 · 3 을 모두 안다(`supported`).

- **옛 equion 과**: equion 0.10.x 는 판 1 만 알고 `ui` 를 모르는 인자로 거절한다. 그러면 화면은 판 1 로 다시 인사해 예전 화면을 쓴다.
- **옛 화면과**: Lectern 0.131~0.133 은 판 1 로 인사한다. equion 0.11 은 판 1 의 꼴(낱말·요청 글·아이콘 없음)로 그대로 답한다.
- **등록의 판**: `equion lectern install` 이 등록에 적는 규약 판은 그 equion 이 말하는 가장 새 판이다. Lectern 0.134 는 등록의 판이 더 낮으면 그 판으로 먼저 인사한다.

규약 판은 요청·응답의 꼴이 바뀔 때만 올린다. 동작과 분석이 늘어나는 것은 catalog 와 form 으로, 새 흐름은 screen 과 form 의 화면 자료로 전해진다. 그래서 equion 에 새 기능을 더할 때는 위 화면 낱말 안에서 만든다. 낱말이 모자랄 때만 Lectern 에 낱말을 더하고(그 판의 결정 기록에), 옛 화면에는 대체 낱말을 보낸다.
요청이 하나 늘어날 때(0.10.1 의 docs)는 판을 그대로 두고 hello 의 `ops` 로 알린다. 화면은 `ops` 에 있는 요청만 쓰고, 없으면(옛 equion) 그 기능을 감춘다.
응답에 칸이 하나 느는 것(0.11.1 의 docs 의 `group`)도 판을 그대로 둔다 — 그 칸을 모르는 화면은 건너뛰고, 칸이 없는 옛 equion 이면 화면이 그 기능을 감춘다.
0.12.0 의 객체 중심(objects · verbs · line · complete · history, 화면 object)도 같다. 판은 2 그대로이고, 화면은 hello 의 `ops` 에 그 요청이 있고 자기가 그 낱말을 알 때만 쓴다. 0.13.0 의 values · digest · view · readonly 도 판은 2 그대로다.

## 9. 등록 파일

`equion lectern install` 은 Lectern 설정 폴더의 `addons\equion.json` 하나를 쓴다. Lectern 은 읽기만 한다.

표 6. 등록 파일의 칸

| 칸 | 뜻 |
|---|---|
| name · tab · extension | `equion` · 탭 이름(기본 Equion) · `.equion` |
| exe · args | 작업 프로세스로 띄울 실행 파일의 전체 경로 · 인자(설치 파일의 런타임이면 `-I -m equion`, 아니면 없음) |
| version · protocol | 등록한 equion 의 판 · 그 equion 이 말하는 가장 새 규약 판 |
| skill | 그 equion 의 스킬 폴더(SKILL.md 가 든 곳, 0.11.1) — Lectern 의 설정 › AI 도구가 이 폴더를 AI 도구의 스킬 폴더와 견주고 맞춘다 |
| installed | 등록한 때 |

스킬과 설명서의 글은 equion 이 정하고 Lectern 은 옮기거나 그리기만 한다(D75). 그래서 스킬 · 설명서가 바뀌어도 Lectern 은 고치지 않는다.

관련: [명령줄 — 파일 명령](cli.md#파일-명령--equion-파일equion-동작) · [파일 형식 — .equion 파일](formats.md#equion-파일--한-분석을-글-파일-하나에)
