# Lectern 에 넘길 일 — Equion 의 객체 목록 · 오른쪽 메뉴 · 객체 화면 · 명령 줄

equion 0.12.0(D76)이 객체 중심 화면과 명령 줄에 쓸 요청 다섯과 화면 하나를 낸다. 이 글은 Lectern 세션이 Equion 탭에 화면 낱말 다섯을 한 번 더하는 데 필요한 것을 적는다.
equion 쪽은 끝났고 시험도 통과했다(test_serve W1~W23 · X1~X15 · test_file_journeys FJ14 · FJ15). 무엇을 고를 수 있고 고른 것으로 무엇을 할 수 있는지는 모두 equion 이
보내므로, 이 일을 한 번 하고 나면 할 일이 늘어도 Lectern 은 그대로다(D74 의 방침).

**결과(2026-12-22)**: Lectern 세션이 만들었다 — 그 저장소의 결정 기록 D255(가지 equion-objects-137, 아직 출시 전). 이 글과 다르게 정한 것은 거기가 맞다: Enter 는 목록에서 ↑ · ↓ 로 고른 것이 있을 때만 받고 아니면 친 줄을 한다 · 목록은 빈 줄과 식 안의 빈자리에서 저절로 뜨지 않는다(Ctrl+Space) · 치는 도중의 오류는 흐리게 · 메뉴는 열두 줄까지이고 나머지는 '더 보기' · 결과 자리는 하나 · 명령 줄로 가는 키는 `/`, F1 은 줄 안에서만 이 줄의 것.

## 1. 무엇을 만드나

사용자가 요청한 것은 셋이다.

- **객체 목록**: 사이드바에서 파일을 펼치면 시리즈 · 그룹 · 식 · 모형 · 시나리오 … 가 묶음별로 보인다.
- **오른쪽 메뉴와 객체 화면**: 한 파일 안에서 여럿을 고르고(Ctrl · Shift) 오른쪽 단추를 누르면 그것으로 할 일(상관 · Granger · VAR · 식 추정 …)이 나온다. 고른 것을 누르면 메인에 그 객체의 화면(정보 · 보기 · 할 일)이 열린다.
- **빠른 실행 줄(명령 줄)**: Equion 메인 화면의 **맨 아래에 화면 너비만큼 긴 한 줄 입력**이 있다. 오른쪽 터미널(PowerShell)의 입력 줄처럼 여기에 명령을 쳐서
  방정식을 만들고 변수를 생성하는 등의 일을 바로 한다. 처음에는 사이드바 맨 아래를 생각했으나 사이드바는 좁아 식 한 줄을 치기에 짧다 — 사용자가 메인 화면의
  맨 아래로 바꿨다(2026-12-22).
- **명령 줄을 돕는 셋**(같은 날 더한 요청 — "명령어를 사용한 History, 명령어 빠른 설명서, 몇 글자 입력하면 명령어 변수 객체 등등 제안(흐린 글자)"):
  몇 글자를 치면 맞는 동작 · 시리즈 · 객체 · 함수 · 선택지가 뜨고 커서 뒤에 흐린 글자로 이어지는 제안, 지금 칠 칸을 보이는 설명 줄과 동작 하나의 설명서(F1 · `? est`),
  이 화면에서 친 줄과 파일의 한 일을 다시 부르는 기록(↑ · ↓ · 기록 창). 무엇을 제안할지는 equion 이 정하고 화면은 그리기만 한다(6.1 · 6.2절).

네 가지 모두 계산 · 기록 · 명령 줄은 지금의 기능 단추와 같은 파일 동작을 쓴다. 할 일 표는 equion 의 표 하나에서 나오고, 메뉴 · 객체 화면 · 명령줄의 `verbs`(Claude) 가 같은 표를 본다.

## 2. 판과 알아보기

- equion 0.12.0 의 hello 응답에서 `ops` 에 `objects` · `verbs` · `line` · `complete` · `history` 가 있다. 규약 판은 2 그대로다.
  `quick` 에 `{"placeholder", "help": "?", "complete": true, "history": true}`.
- Lectern 은 hello 의 `ui` 에 아래 낱말을 더해 보낸다. equion 은 화면이 알린 낱말만 쓰므로, 이 낱말을 보내지 않으면 equion 0.12 와도 지금 화면 그대로 돈다.

표 1. 더할 화면 낱말

| 묶음 | 더할 낱말 | 뜻 |
|---|---|---|
| features | `objects` | 묶음별 객체 목록 (요청 objects) |
| features | `multi` | 한 파일 안에서 여럿 고르기 |
| features | `verbs` | 오른쪽 메뉴의 내용을 equion 이 (요청 verbs) |
| features | `object-screen` | 객체 화면 (요청 screen, name object) |
| features | `quickline` | Equion 메인 화면 맨 아래의 명령 줄 — 화면 너비만큼 긴 한 줄 입력, 제안 · 흐린 글자 · 설명 줄 · 기록 (요청 line · complete · history) |
| commands | `object` | `{"object": {"path", "names"}}` — 객체 화면을 연다(지금은 equion 이 보내지 않지만 낱말을 받아 둔다) |
| icons | `series` · `group` · `scenario` | 시리즈 · 그룹 · 시나리오 행의 그림 |

- **옛 equion 과**: `ops` 에 `objects` 가 없으면(0.11.x) 지금의 outline 행 · 고정 메뉴(열기 · 맡기기 · 경로 복사)를 쓰고 빠른 실행 줄은 감춘다.
- 요청과 응답의 꼴 전체는 equion 저장소의 규약 문서(`docs/reference/protocol.md` 4.1절)에 있다. 아래는 화면을 만들 때 볼 것만 줄였다.

## 3. 객체 목록 — 요청 objects

파일을 펼칠 때 `outline` 대신 `objects(path)` 를 부른다(개요 행의 글은 응답의 `head`).

```json
{"path": "나라.equion", "title": "가상 나라 분기 모형", "revision": 7,
 "head": "나라.equion · 분기 1980Q1~2024Q4 · 표본 1985Q1~2019Q4 · 고친 차례 7",
 "select": "한 파일 안에서 Ctrl·Shift 로 여럿을 고른다 — 시리즈와 그룹은 함께 고를 수 있다",
 "sections": [
   {"kind": "series", "label": "시리즈", "count": 16, "folded": false,
    "items": [{"name": "Y", "kind": "series", "icon": "series", "info": "실질 생산(GDP) — 연율 · 단위 … · 1980Q1~2024Q4"}, …]},
   {"kind": "result", "label": "풀이 결과", "count": 4, "folded": true, "items": […]},
   {"kind": "group", "label": "그룹", …}, {"kind": "equation", "label": "식", …}, {"kind": "model", "label": "모형", …},
   {"kind": "scenario", "label": "시나리오", "items": [{"name": "nara:s1", "label": "nara · s1", "kind": "scenario", "icon": "scenario", "info": "별칭 _1 · 외생 경로 1", "stale": false}]},
   {"kind": "text", "label": "메모", …}]}
```

- 파일 행 아래에 맨 먼저 개요 행(지금처럼), 그 아래에 묶음 행(깊이 1, 접고 펼침), 그 아래에 항목 행(깊이 2)을 둔다. 묶음 행에는 수를 함께 보인다(`시리즈 16`).
- `folded` 가 참인 묶음은 처음에 접어 둔다(풀이 결과, 서른 개가 넘는 시리즈). 펼침 상태는 지금의 `st.open` 처럼 파일 · 묶음마다 기억한다.
- 맨 위 거르기 칸은 파일 이름 · 제목에 더해 펼친 파일의 항목 이름 · `info` 도 거른다. 맞는 항목이 있는 묶음은 접혀 있어도 펼쳐 보인다.
- 항목 행의 그림은 `icon`(낱말), 마우스를 올리면 `info`, `stale` 이면 지금처럼 '낡음'. 시나리오는 `label` 을 보이고 `name`(`모형:시나리오`)을 쓴다.
- 고친 뒤(run 의 `changed`) · 감시가 알릴 때는 그 파일의 objects 를 다시 부른다(지금 outline 을 다시 부르는 자리).

## 4. 여럿 고르기와 오른쪽 메뉴 — 요청 verbs

- **고르기**: 누르면 그것 하나, Ctrl 은 더하고 빼기, Shift 는 같은 파일의 보이는 행 가운데 사이를 모두. 다른 파일의 행을 누르면 고른 것을 비우고 그것 하나. 개요 행을 고르면 이름 없이(파일 전체).
- **메뉴**: 오른쪽 단추를 누른 행이 고른 것에 없으면 그것 하나만 고른 뒤 `verbs(path, names)` 를 부른다.

```json
{"names": ["Y", "CP"], "kinds": ["series", "series"], "message": null,
 "items": [{"id": "many.corr", "label": "상관", "group": "보기", "form": false, "changes": false, "default": false,
            "command": "equion 나라.equion an corr Y CP", "tip": "… — equion 나라.equion an corr Y CP",
            "do": {"run": "an", "values": {"a:analysis": "corr", "a:target": ["Y", "CP"]}}},
           {"id": "many.granger", "label": "Granger 인과", "group": "보기", "form": true, …,
            "do": {"form": "an", "values": {"a:analysis": "granger", "a:target": ["Y", "CP"]}}}, …]}
```

- 메뉴는 `group` 으로 나눠 '보기' 와 '할 일' 사이에 구분선을 둔다. 항목의 마우스 설명은 `tip`. 폼이 열리는 항목(`form` 참)은 이름표 뒤에 `…` 을 붙인다.
- 누르면 그 파일의 Equion 화면(없으면 연다)에서 지금의 `doCommand(pane, item.do)` 그대로 — `form` 이면 폼이 처음 값으로 열리고, `run` 이면 실행해 결과를 보인다.
- `items` 가 비면 `message`(예: '고른 것이 섞여 있습니다 — 같은 종류끼리 고르세요') 를 누를 수 없는 한 줄로 보인다.
- 맨 아래 고정 항목 둘을 그대로 둔다 — 'Claude 에게 맡기기'(요청 글은 hello 의 `prompts.objects` 에 `{path}` · `{names}`(띄어 쓴 이름들)를 채운다 — 하나면 지금처럼 `object`) · '경로 복사'.
- 키보드: 메뉴 키 · Shift+F10 도 같은 메뉴.

## 5. 객체 화면 — 요청 screen (name object)

항목 행을 누르면(또는 여럿을 고른 뒤 Enter) 지금 `view` 를 부르는 대신 `screen("object", {path, names})` 를 부르고 그 파일의 Equion 탭 메인 자리에 블록을 그린다.

```json
{"name": "object", "title": "Y", "sub": "나라.equion · 분기 … · 고친 차례 7", "path": "나라.equion", "names": ["Y"], "kinds": ["series"], "revision": 7,
 "blocks": [{"type": "md", "md": "**시리즈 Y** — 실질 생산(GDP) · 단위 … · 1980Q1~2024Q4."},
            {"type": "buttons", "title": "보기", "note": "…", "items": [
               {"id": "series.show", "label": "개요", "primary": true, "into": "view", "changes": false, "tip": "…",
                "do": {"run": "show", "values": {"a:target": "Y"}}}, …]},
            {"type": "buttons", "title": "할 일", "note": "…", "items": [
               {"id": "series.log", "label": "로그로 새 시리즈", "changes": true, "do": {"form": "genr", "values": {"a:expr": "Y_L = log(Y)"}}}, …]},
            {"type": "md", "id": "view", "md": "# Y — 나라.equion\n\n…(첫 보기)"}]}
```

- 블록은 지금의 `blockHtml` 로 그린다. 위쪽 기능 단추 줄과 폼 자리는 그대로 두고, 객체 화면은 결과 자리에 놓는다 — 폼을 열면 지금처럼 폼이 위에 온다.
- `into: "view"` 인 단추를 누르면 `run` 의 결과 md 로 `id` 가 `view` 인 블록만 바꿔 그리고, 그 위에 지금처럼 명령 한 줄(`command`)을 붙인다. 누른 단추를 눌린 모양으로 둔다.
- `into` 가 없는 단추는 `doCommand` 그대로다. 파일을 고친 뒤(`changed`)에는 objects 와 이 화면을 다시 부른다.
- 이름 없는 화면(개요 행)은 파일 전체의 보기 · 할 일이다.
- 문서 탭의 제목은 `title`, 머리의 작은 글은 `sub`. 하위 호환을 위해 `?name=` 해시(지금의 `viewName`)도 이 화면으로 열면 된다.

## 6. 명령 줄(빠른 실행 줄) — 요청 line

파일을 연 Equion 화면(파일 개요 · 객체 화면 · 폼과 결과가 있는 그 문서 탭)마다 **맨 아래에 화면 너비만큼 긴 한 줄 입력**을 둔다. 오른쪽 터미널의 입력 줄처럼
결과가 위로 쌓여도 입력 줄은 늘 맨 아래에 붙어 있다(결과 자리만 스크롤된다).

- **대상 파일**: 그 화면의 파일이다 — 고를 것이 없다. 입력 왼쪽에 프롬프트처럼 파일 이름을 고정폭 글꼴로 둔다(`나라.equion ›`). 파일이 없는 시작 화면에는 두지 않는다.
- **안내 글**: hello 의 `quick.placeholder`(예: `빠른 실행 — 예: YD = Y - T · ls eq1 dlog(CP) c dlog(Y) · an granger Y CP · ? 도움말`).
- **미리보기**: 치는 동안(250ms 쉬면) `line(path, text, dry=true)` — 응답 `{"action", "command", "changes", "label"}` 의 `command` 를 입력 줄 바로 위에 작은 한 줄로
  (`→ est eq_cp 'CP c Y' --method ls`). 파일을 고치는 명령(`changes`)이면 그 줄에 표시를 둔다. `input` 오류면 그 글을 같은 자리에 오류 색으로.
- **실행**: Enter 면 `line(path, text, revision)` — 응답은 run 과 같은 꼴(`title` · `md` · `command` · `changed` · `summary` · `outline`?)에 `line` 이 붙는다.
  그 화면의 결과 자리에 지금의 `drawOut` 처럼 그리고(맨 위에 친 줄과 명령 한 줄), 결과가 보이게 스크롤한다. 입력 줄은 비우고 초점은 그대로 두어 다음 줄을 바로 친다.
  파일을 고쳤으면(`changed`) 지금처럼 사이드바 목록과 머리를 다시 읽는다. 객체 화면에서 쳤으면 그 객체 화면도 다시 부른다.
- **도움말**: `?` 의 응답은 `{"help": true, "md": …}` — 결과 자리에 그린다. `? est` · `est ?` · `help granger` 처럼 이름을 붙이면 그 동작(줄이기 `ls` 도) ·
  분석 하나의 설명서(꼴 · 자리 표 · 선택지 표(고를 값 · 기본) · 예)가 온다(`"topic"` 칸). 모르는 이름이면 까닭과 꼴 표.
- **기록**: ↑ · ↓ 로 앞서 친 줄(프로젝트마다 최근 50줄, 껐다 켜도 남게 — 화면마다가 아니라 프로젝트 하나의 기록, 틀린 줄과 보기만 한 줄도). Esc 는 입력을 비운다.

### 6.1 제안 · 흐린 글자 · 설명 줄 — 요청 complete

몇 글자를 치면 equion 이 그 자리에 맞는 것을 제안한다 — 동작 · 시리즈 · 그룹 · 식 · 모형 · 시나리오 · 함수(`dlog(` · `@pc(` …) · 선택지(`--method`) · 고를 값(`ls|tsls…`) ·
기간(해를 치면 `2015Q1…`) · 파일(경로 칸). 무엇을 제안할지는 파일과 동작 등록을 아는 equion 이 정하고, 화면은 그리기만 한다.

```json
// complete(path, text, cursor, history) — history 는 화면이 기억한 최근 줄(새것 먼저, 200줄까지)
{"text": "ls CP c dlog(C", "cursor": 14, "state": "expr",
 "items": [{"label": "CP", "insert": "CP", "kind": "series", "detail": "민간소비 · 가상 단위"}, {"label": "CPI", …}],
 "ghost": "P", "accept": {"from": 13, "to": 14, "text": "CP"}, "ghost_from": "history"?,
 "token": {"from": 13, "to": 14, "text": "C"},
 "hint": {"action": "est", "label": "식 추정 — OLS", "help": "…", "usage": "ls 이름 식 [--cov …] [--lags N] [--weights 식]",
          "parts": [{"text": "ls", "kind": "action"}, {"text": "이름", "kind": "arg"}, {"text": "식", "kind": "arg", "current": true}, …],
          "now": {"name": "식", "help": "추정식(방정식 문법 — …)"}, "example": "ls eq1 dlog(CP) c dlog(Y)", "changes": true}}
```

- **흐린 글자(ghost)**: 커서 뒤에 흐린 색으로 `ghost` 를 잇는다. 앞서 친 줄(화면의 기록 → 파일의 한 일)이 지금 글로 시작하면 그 줄의 나머지(`ghost_from: "history"`),
  아니면 첫 제안의 나머지. **Tab** 이나 **→**(커서가 끝일 때)로 받으면 `accept` 의 `from`~`to` 를 `text` 로 바꾼다(대소문자를 파일의 표기로 고쳐 넣는다).
- **제안 목록(items)**: 입력 줄 바로 위에 뜨는 작은 목록(줄이 맨 아래라 위로 연다, 8줄 남짓). 줄마다 `label`, 오른쪽에 흐린 `detail`, 앞에 `kind` 의 그림.
  `kind` 는 action · help · series · group · equation · model · system · var · vecm · graph · table · text · scenario · function · option · choice · period · file · analysis · history.
  목록이 열려 있으면 ↑ · ↓ 가 목록을 오가고 Tab · Enter 가 고른 것을 받는다(그 낱말 자리 `token` 을 `insert` 로). Esc 는 목록만 닫는다. Ctrl+Space 로 언제든 연다.
- **설명 줄(hint)**: 입력 줄 바로 위(목록이 없을 때)에 지금 동작의 꼴 `parts` 를 한 줄로 — `current` 인 칸을 굵게, 옆에 `label` 과 `now.help`(지금 칠 칸의 뜻).
  `changes` 면 '파일을 고침' 표시. 미리보기(dry 의 `→ 명령`)는 같은 줄의 오른쪽에. 모르는 명령이면 `hint.error` 를 오류 색으로.
- **빈 줄**: 아무것도 치지 않고 초점을 두거나 Ctrl+Space 면 `items` 가 기록이다(`kind` history — `detail` 이 '이 화면에서' 면 화면의 기록, '한 일' 이면 파일의 한 일).
- **부르는 때**: 칠 때마다(120ms 쉬면, 앞 요청이 끝나지 않았으면 마지막 것만) — equion 은 파일이 그대로면 다시 읽지 않아 한 번에 수 ms 다. 파일은 바꾸지 않는다.

### 6.2 기록 창 — 요청 history

- 입력 줄 오른쪽 끝에 작은 단추 둘 — **기록**(Ctrl+R) · **?**(F1 — 커서가 있는 동작의 설명서, 없으면 `?`).
- F1 은 Lectern 사용설명서의 키이고 Ctrl+R 은 웹 화면의 새로 고침과 겹친다 — 입력 줄에 초점이 있을 때만 이 줄의 것으로 받거나, Lectern 의 키 체계에 맞는 다른 키로 정한다(정한 키를 알려 주면 equion 의 설명서를 맞춘다). 단추와 `? est` 는 키와 상관없이 있어야 한다.
- 기록 창은 입력 줄 위로 열리는 목록이다. 위에 '이 화면에서'(화면이 기억한 줄 — 틀린 줄은 흐리게), 아래에 '이 파일의 한 일'(`history(path, limit)` — `{"items": [{"cmd", "who", "at", "summary"}]}`,
  누가(Claude · Lectern · 터미널) · 언제 · 결과 한 줄). 맨 위 찾기 칸으로 거른다. 줄을 누르면 입력 줄에 넣기만 하고(Enter 는 사람이), 두 번 누르면 바로 한다.
- 터미널의 Claude 가 같은 파일에 한 명령도 '한 일' 에 있어 그대로 다시 칠 수 있다 — 사람과 Claude 가 명령을 주고받는 길이다.

- **초점**: 결과 자리를 누르면 초점이 결과로 가고(글을 고르고 복사할 수 있게), 입력 줄을 누르거나 화면에서 단축키로 돌아온다 — 단축키는 Lectern 의 키 체계에 맞춰 정한다.
  폼이 열려 있어도 입력 줄은 그대로 있다(폼의 Enter 와 섞이지 않게 초점이 있는 쪽만).
- **오류**: `input` 은 입력 줄 위의 미리보기 자리에(토스트 말고), `conflict` 는 지금처럼 다시 읽게, `busy` 는 잠시 뒤 다시.
- **지킬 것**: 이 줄은 셸이 아니다 — 글은 equion 작업 프로세스의 `line` 으로만 가고, equion 은 자기 파일 명령만 읽는다(다른 프로그램의 명령 문법은 받지 않는다).
  Lectern 의 터미널 · 명령 실행과 잇지 않는다.

치는 꼴은 equion 이 정한다 — 지금은 `equion 파일.equion` 뒤에 칠 명령 그대로에 줄이기 셋(`이름 = 식`, `ls · tsls · nls · gmm · liml · wls 이름 식`(이름을 빼면 `eq_목표변수`), 따옴표 없는 마지막 식 · 글). 꼴이 늘어도 Lectern 은 그대로다.

## 7. 시험

Lectern 의 시험(pytest · 화면 점검)에 다음을 더하길 권한다. 실제 equion 은 지금처럼 `EQUION_EXE` → PATH → 옆 저장소의 `.venv` 차례로 찾는다.

- 예제로 만든 나라.equion 을 펼치면 묶음(시리즈 · 풀이 결과(접힘) · 식 · 모형 …)과 개요 행 · 거르기 칸이 항목까지 거른다.
- Y · CP · I 를 Ctrl 로 골라 오른쪽 단추 — 메뉴에 '상관' · 'Granger 인과…' · 'VAR…', '보기' 와 '할 일' 사이 구분선 · 맡기기 · 경로 복사. 'Granger 인과…' 는 분석 폼이 대상 Y CP I 로 열린다.
- 시리즈와 식을 섞어 고르면 메뉴에 까닭 한 줄.
- 식 하나를 누르면 객체 화면 — 결과표가 첫 보기, '진단' 단추는 아래 자리만 바뀐다, 'Wald 계수 제약…' 은 폼.
- 명령 줄 — 파일을 연 Equion 화면의 맨 아래에 화면 너비의 입력 줄과 파일 이름(`나라.equion ›`), 시작 화면에는 없음. `ls CP c Y` 를 치면 위에 미리보기 `est eq_cp …`,
  Enter 면 결과 자리에 결과 · 목록에 eq_cp · 입력 줄은 비고 초점은 그대로, ↑ 로 다시 부름, `foo` 는 미리보기 자리에 오류, `?` 는 도움말. 결과가 길어져도 입력 줄은 맨 아래에 보인다.
- 제안 — `an gr` 을 치면 흐린 `anger` 와 위로 열린 목록, Tab 으로 받으면 `an granger`. `an granger Y C` 에 목록 CP · CPI, 받으면 `C` 만 바뀐다. `ls CP c Y --method ` 에 ls · tsls ….
  설명 줄에 `an granger 대상… [--lags N] …` 의 지금 칸이 굵다. 앞서 친 줄이 있으면 두 글자째부터 그 줄의 나머지가 흐리게.
- 기록 · 설명서 — Ctrl+R 의 창에 화면의 줄과 파일의 한 일(터미널에서 친 것도), 누르면 입력 줄로. F1(또는 `? est`)에 그 동작의 설명서.
- 옛 equion(0.11.1)과 — 지금 화면 그대로(objects 없이 outline 행 · 고정 메뉴), 빠른 실행 줄은 없다.
- equion 저장소의 `installer/lectern_check.py` 는 옆 저장소의 Equion 화면 점검을 새 equion 으로 돌린다 — 0.12.0 으로 지금 점검들이 모두 통과했다(옛 화면은 그대로 돈다).

## 8. 결정 기록에 적을 것

- 원칙 1 · 5 의 예외(Equion 탭)는 넓히지 않는다 — 새 요청 다섯도 읽기와 equion 의 파일 동작뿐이고, 빠른 실행 줄은 equion 의 `line` 으로만 간다.
- 낱말 다섯을 더한 판과, 그 판부터 equion 의 할 일 · 꼴이 늘어도 Lectern 은 그대로라는 것(D74 · equion D76).
