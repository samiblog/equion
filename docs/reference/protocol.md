# 작업 프로세스 규약 — equion serve

Lectern 의 Equion 탭이 equion 을 띄워 두고 JSON 한 줄씩 주고받는 약속이다. 판 2 부터는 시작 화면·폼·알림까지 equion 이 '화면 자료'로 보내고 Lectern 은 정한 화면 낱말로 그리기만 하므로, equion 에 기능이 늘어도 Lectern 은 그대로 둔다.

## 1. 누가 쓰나

사람이 직접 칠 일은 드물다. Lectern 이 Equion 탭을 처음 열 때 등록된 equion 을 전체 경로로 띄우고, 탭을 닫거나 Lectern 이 끝날 때 끝낸다. 다른 앱도 같은 규약으로 equion 을 쓸 수 있다.

```text
equion serve --stdio 폴더 [--who lectern]
```

- **폴더**: 프로젝트 폴더. 요청의 경로는 모두 이 폴더 안의 상대 경로만 받는다.
- **--who**: 파일의 '한 일' 기록에 남는 '누가'(기본 `lectern`). 터미널의 Claude 가 친 명령은 `claude`, 사람이 친 명령은 `terminal` 로 남아 섞여도 구별된다.

## 2. 주고받는 꼴

표준 입력으로 요청 한 줄, 표준 출력으로 응답 한 줄을 UTF-8 JSON 으로 주고받는다. 한 번에 하나씩 하고, 다음 요청은 앞 응답을 받은 뒤 보낸다.

```text
→ {"id": 1, "op": "outline", "args": {"path": "분기/나라.equion"}}
← {"id": 1, "ok": true, "result": {…}, "seconds": 0.004, "said": ""}
← {"id": 2, "ok": false, "error": "폴더 밖을 가리키는 경로입니다: ../x.equion", "kind": "denied", "seconds": 0.0, "said": ""}
```

- **뜰 때 한 줄**: 요청을 받기 전에 `{"ready": true, "protocol": 2, "equion": "0.11.0", "root": …, "pid": …, "seconds": …}` 을 먼저 쓴다. 폴더가 없으면 `{"ready": false, "error": …}` 을 쓰고 종료 코드 3 으로 끝난다.
- **said**: 그 요청을 하는 동안 엔진이 화면에 찍은 글. 응답 줄과 섞이지 않게 따로 모은다. 표준 출력에는 JSON 줄만 나간다.
- **끝내기**: 표준 입력을 닫거나 `{"op": "bye"}` 를 보내면 종료 코드 0 으로 끝난다.
- **취소**: 프로세스를 끝낸다. 파일은 임시 파일에 쓴 뒤 바꿔 끼우므로 반쯤 쓴 채 남지 않는다. 다음 요청 때 다시 띄우면 된다.

## 3. 요청 열여섯 가지

표 1. 요청과 하는 일

| 요청 | 받는 것 | 돌려주는 것 | 파일을 고치나 |
|---|---|---|---|
| hello | protocol, client, client_version, ui(판 2) | equion 판, 정한 규약 판, 맞는지, 받는 요청(ops), 판 2 면 쓸 낱말(ui)과 요청 글(prompts), 빠른 실행 줄의 안내 글(quick — 0.12.0) | 아니오 |
| list | folder | 폴더 안의 .equion 파일(하위까지) — 경로·이름·크기·고친 때·고친 차례·제목 | 아니오 |
| outline | path | 파일 개요 — 주기·기간·표본·시리즈·객체(낡음·시나리오)·낡은 결과·최근에 한 일, 판 2 면 객체의 icon 과 머리 한 줄(head) | 아니오 |
| catalog | 없음 | 동작 목록과 폼 모양 — 동작마다 이름·이름표·묶음·인자·선택지·도움말·예, 분석 목록 | 아니오 |
| view | path, name, charts | 파일 개요나 시리즈·객체 하나를 Lectern 문서(md)로 | 아니오 |
| run | path, action, args, opts, values, context, charts, revision | 동작의 결과(md·data·요약), 다시 칠 명령, 고쳤으면 새 개요 | 동작에 따라 |
| new | path, example 또는 data, freq, start, end, title | 새 .equion 파일의 결과와 개요 | 새 파일 하나 |
| check | path | 형식 검사와 낡은 결과 | 아니오 |
| docs | 없음 | 함께 설치된 사람용 문서 — 문서마다 file · title · group · text(md). group 은 chapter(Lectern 사용설명서의 Equion 장) · guide(따라하기) · manual(사용설명서) (0.10.1, group 은 0.11.1) | 아니오 |
| screen | name, context | 화면 하나의 블록들 — 시작 화면(start), 객체 화면(object — 0.12.0) (판 2, 0.11.0) | 아니오 |
| form | action, path, values, changed, context | 동작 하나의 폼 — 칸·값·오류·미리보기·만들 수 있는지·단추 글 (판 2, 0.11.0) | 아니오 |
| objects | path | 사이드바의 객체 목록 — 묶음마다 이름·종류·아이콘·한 줄 설명·낡음·접어 둘지 (0.12.0) | 아니오 |
| verbs | path, names | 고른 이름들로 할 수 있는 일 — 오른쪽 메뉴의 항목(이름표·갈래·도움말·명령 줄·누르면 할 명령) (0.12.0) | 아니오 |
| line | path, text, dry, charts, revision | 빠른 실행 줄 한 줄을 동작 하나로 읽어 run 처럼 한다. dry 면 읽은 명령만, `?` 면 칠 수 있는 꼴, `? 동작` 이면 그 동작의 설명서 (0.12.0) | 동작에 따라 |
| complete | path, text, cursor, history | 명령 줄의 제안 — 지금 치는 낱말에 맞는 이름들, 흐린 글자와 받으면 바꿀 곳, 지금 칠 것의 설명 (0.12.0) | 아니오 |
| history | path, limit | 이 파일의 한 일로 된 명령 기록 — 명령 · 누가 · 언제 · 결과 한 줄, 새것 먼저 (0.12.0) | 아니오 |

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
| commands | open · form · run · view · docs · ask · object |
| features | suggest · suffix · more · sections · preview · live · notice · objects · multi · verbs · object-screen · quickline |
| icons | equation · model · note · chart · table · other · series · group · scenario |

- **블록**: `md` 는 Lectern 문서 조각, `form` 은 그 자리에 동작의 폼(form 요청으로 받는다), `list` 는 누르면 명령을 하는 줄들(비었을 때의 글 `empty`), `buttons` 는 단추들(`primary` 하나를 두드러지게, 아래 `note`).
- **칸**: 모든 칸은 `name`·`label`·`kind`·`value` 를 갖고, 필요하면 `required`·`help`·`placeholder`·`choices`(value·label·desc)·`section`(절 이름)·`more`(더 보기에 접기)·`suffix`(칸 옆에 고정할 글)·`suggest`(이름 후보)·`accept`(project-file 의 확장자)·`empty`(고를 파일이 없을 때의 안내)·`error` 를 붙인다.
- **project-file · project-folder**: 화면이 프로젝트의 파일과 폴더를 목록으로 보인다. 값은 프로젝트 안의 상대 경로이고, equion 이 폴더 안인지 다시 본다.
- **명령**: 단추와 목록의 `do` 는 `{"open": 경로}` · `{"form": 동작, "values": …}` · `{"run": 동작, "values": …}` · `{"view": 이름}` · `{"docs": "follow-01-quarterly.md"}` · `{"ask": 요청 글}` 가운데 하나다. ask 는 터미널에 글을 넣기만 하고 Enter 는 누르지 않는다.

폼 하나는 이런 꼴이다(빈 파일을 고른 새 파일 폼, 줄임).

```json
{"action": "new", "scope": "project", "title": "새 Equion 파일",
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

- **objects 의 응답**: `{"path", "title", "revision", "head", "select", "sections": [{"kind", "label", "count", "folded", "items": [{"name", "label"?, "kind", "icon", "info", "stale"?}]}]}`. 묶음은 시리즈 · 풀이 결과 · 그룹 · 식 · 시스템 · VAR · VECM · 모형 · 시나리오 · 그래프 · 표 · 메모 차례다. 풀이 결과와 30개가 넘는 시리즈는 접어 둔다(`folded`). 시나리오의 이름은 `모형:시나리오` 꼴이고, 보일 글은 `label` 이다.
- **verbs 의 응답**: `{"names", "kinds", "items": [{"id", "label", "group", "tip", "command", "changes", "form", "default", "do"}], "message"}`. `do` 는 판 2 의 명령(`{"form": 동작, "values": …}` 이나 `{"run": 동작, "values": …}`)이다. `form` 이 참이면 폼을 열어 선택지를 고르게 하고, 거짓이면 바로 한다. 같은 종류끼리 고르지 않아 할 일이 없으면 `items` 는 비고 `message` 에 까닭이 있다. 시리즈와 그룹은 함께 고를 수 있다(그룹은 구성원으로 센다).
- **객체 화면**: `screen` 에 `{"name": "object", "context": {"path": …, "names": […]}}`. 블록은 머리(md) · '보기' 단추 · '할 일' 단추 · 첫 보기(`id` 가 `view` 인 md) 차례다. 단추에 `"into": "view"` 가 있으면 run 의 결과 md 를 그 자리에 바꿔 넣는다. 없으면(폼을 여는 것·파일을 고치는 것) 보통의 run·form 처럼 한다. names 가 비면 파일 전체의 화면이다.
- **line**: 친 글은 `equion 파일.equion` 뒤에 칠 명령 그대로다. 줄이기는 셋뿐이다 — `이름 = 식`(genr), `ls·tsls·nls·gmm·liml·wls 이름 식`(est — 이름을 빼면 `eq_목표변수`), 따옴표 없이 친 마지막 식·글. 응답은 run 과 같고 `line` 에 친 글이 붙는다. `dry` 면 `{"action", "command", "changes", "label"}` 만, `?` 면 `{"help": true, "md"}` 다. 틀린 줄은 `input` 으로 까닭과 꼴을 알린다. hello 의 `quick.placeholder` 를 입력 칸의 안내 글로 쓴다. `? est` · `est ?` · `help granger` 는 동작 · 분석 하나의 설명서(`{"help": true, "topic", "md"}` — 꼴 · 자리 · 선택지 표 · 예)다.
- **complete 의 응답**: `{"text", "cursor", "state", "items": [{"label", "insert", "kind", "detail"}], "token": {"from", "to", "text"}, "ghost", "accept": {"from", "to", "text"}, "ghost_from"?, "hint"}`. `items` 는 지금 치는 낱말(`token`)에 맞는 것 — 첫 낱말이면 동작 · 줄이기 · 시리즈, 식 안이면 시리즈 · 그룹 · 함수(`dlog(` · `@pc(` …), 자리마다 그 종류(wald 는 식, solve 는 모형, `--scenario` 는 그 모형의 시나리오, 경로는 폴더 안의 자료 파일), `--` 뒤면 그 동작의 선택지, 고를 값이 있는 선택지 뒤면 그 값, 기간 자리면 자료 · 표본의 처음과 끝(해를 치면 그 해의 분기 · 달). 빈 줄이면 기록(`kind` history). `ghost` 는 커서 뒤에 흐리게 이을 글이고 받으면 `accept` 의 범위를 그 글로 바꾼다 — 앞서 친 줄(화면이 보낸 `history` 먼저, 그다음 파일의 한 일)이 지금 글로 시작하면 그 줄의 나머지(`ghost_from` 이 history), 아니면 첫 제안의 나머지다. `hint` 는 `{"action", "label", "help", "usage", "parts": [{"text", "kind", "current"}], "now": {"name", "help"}, "example", "changes"}` — 지금 동작의 꼴과 지금 칠 칸, 모르는 명령이면 `{"error"}`. 파일이 그대로면 다시 읽지 않으므로 칠 때마다 불러도 된다.
- **history 의 응답**: `{"path", "items": [{"cmd", "who", "at", "summary"}]}` — 보기만 한 명령(show · an)은 파일에 남지 않으므로 화면이 따로 기억한다(complete 의 `history`).
- **요청 글 objects**: 고른 것을 'Claude 에게 맡기기' 할 때 — `{path}` · `{names}`(띄어 쓴 이름들). Claude 는 `equion 파일 verbs 이름…` 으로 같은 메뉴를 명령과 함께 본다.

이 낱말을 모르는 화면(Lectern 0.136 까지)은 새 요청을 쓰지 않으므로 그대로다. 객체 화면의 단추는 buttons 를 모르면 md 로 간다.

## 5. 오류의 종류

표 4. 오류의 kind

| kind | 뜻 | 화면이 할 일 |
|---|---|---|
| input | 입력이 틀렸다 — 없는 이름, 틀린 식, 모르는 인자, 꼭 적을 칸이 빔, 깨진 파일, 읽기 전용 | 글을 보이고 폼을 고치게 한다 |
| denied | 받지 않는 요청 — 폴더 밖·숨김 경로, 모르는 요청·동작 | 글을 보인다(화면의 잘못이므로 드물다) |
| conflict | 본 판이 낡았다 | 파일을 다시 읽고 다시 고르게 한다 |
| busy | 다른 프로그램이 같은 파일을 고치는 중 | 잠시 뒤 다시 하게 한다 |
| internal | 예상 못 한 오류 — detail 에 자세한 내용 | 글과 자세한 내용을 보인다. 프로세스는 살아 있다 |

## 6. 지키는 것

- **폴더 안만**: 경로는 글자로 먼저 본 뒤(드라이브 글자·`\\서버` 경로·`..`·숨김 이름은 바로 거절) 실제 경로로 다시 본다. 링크·정션으로 폴더 밖을 가리켜도 거절한다. Windows 의 숨김·시스템 속성이 붙은 경로도 받지 않는다. 폼의 경로 칸과 문맥(context 의 folder)도 같다.
- **등록된 것만**: 요청은 위 열여섯 가지와 bye 뿐이고, run 과 line 은 등록된 동작만 받는다. 식은 방정식 파서의 허용 목록을 통과해야 계산된다. 빠른 실행 줄은 equion 의 명령만 읽는다 — 다른 프로그램의 명령 문법은 받지 않는다.
- **Python 을 돌리지 않는다**: 스크립트의 Python 단계와 노트의 Python 블록은 건너뛴다(EQUION_NO_PYTHON). 그런 일은 터미널에서 한다.
- **바깥에 요청하지 않는다**: 인터넷에 닿는 동작이 없다.
- **함께 쓰기**: 고치는 동작은 파일의 자물쇠 안에서 읽고, 고치고, 한 일을 적고, 쓴다. 터미널의 명령과 한꺼번에 고쳐도 둘 다 남는다.

## 7. 판이 맞는지

화면은 hello 에 자기가 바라는 규약 판(과 판 2 면 낱말)을 보내고, equion 은 아는 판이면 그 판으로 정해 `protocol` 로 돌려준다. equion 0.11 은 판 1 과 2 를 모두 안다(`supported`).

- **옛 equion 과**: equion 0.10.x 는 판 1 만 알고 `ui` 를 모르는 인자로 거절한다. 그러면 화면은 판 1 로 다시 인사해 예전 화면을 쓴다.
- **옛 화면과**: Lectern 0.131~0.133 은 판 1 로 인사한다. equion 0.11 은 판 1 의 꼴(낱말·요청 글·아이콘 없음)로 그대로 답한다.
- **등록의 판**: `equion lectern install` 이 등록에 적는 규약 판은 그 equion 이 말하는 가장 새 판이다. Lectern 0.134 는 등록의 판이 더 낮으면 그 판으로 먼저 인사한다.

규약 판은 요청·응답의 꼴이 바뀔 때만 올린다. 동작과 분석이 늘어나는 것은 catalog 와 form 으로, 새 흐름은 screen 과 form 의 화면 자료로 전해진다. 그래서 equion 에 새 기능을 더할 때는 위 화면 낱말 안에서 만든다. 낱말이 모자랄 때만 Lectern 에 낱말을 더하고(그 판의 결정 기록에), 옛 화면에는 대체 낱말을 보낸다.
요청이 하나 늘어날 때(0.10.1 의 docs)는 판을 그대로 두고 hello 의 `ops` 로 알린다. 화면은 `ops` 에 있는 요청만 쓰고, 없으면(옛 equion) 그 기능을 감춘다.
응답에 칸이 하나 느는 것(0.11.1 의 docs 의 `group`)도 판을 그대로 둔다 — 그 칸을 모르는 화면은 건너뛰고, 칸이 없는 옛 equion 이면 화면이 그 기능을 감춘다.
0.12.0 의 객체 중심(objects · verbs · line · complete · history, 화면 object)도 같다. 판은 2 그대로이고, 화면은 hello 의 `ops` 에 그 요청이 있고 자기가 그 낱말을 알 때만 쓴다.

## 8. 등록 파일

`equion lectern install` 은 Lectern 설정 폴더의 `addons\equion.json` 하나를 쓴다. Lectern 은 읽기만 한다.

표 5. 등록 파일의 칸

| 칸 | 뜻 |
|---|---|
| name · tab · extension | `equion` · 탭 이름(기본 Equion) · `.equion` |
| exe · args | 작업 프로세스로 띄울 실행 파일의 전체 경로 · 인자(설치 파일의 런타임이면 `-I -m equion`, 아니면 없음) |
| version · protocol | 등록한 equion 의 판 · 그 equion 이 말하는 가장 새 규약 판 |
| skill | 그 equion 의 스킬 폴더(SKILL.md 가 든 곳, 0.11.1) — Lectern 의 설정 › AI 도구가 이 폴더를 AI 도구의 스킬 폴더와 견주고 맞춘다 |
| installed | 등록한 때 |

스킬과 설명서의 글은 equion 이 정하고 Lectern 은 옮기거나 그리기만 한다(D75). 그래서 스킬 · 설명서가 바뀌어도 Lectern 은 고치지 않는다.

관련: [명령줄 — 파일 명령](cli.md#파일-명령--equion-파일equion-동작) · [파일 형식 — .equion 파일](formats.md#equion-파일--한-분석을-글-파일-하나에)
