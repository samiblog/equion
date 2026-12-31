# 명령줄 참조

`equion`은 설치하면 생기는 명령입니다(`uv run equion …` 또는 `python -m equion …`도 같다). 아래 도움말은 실제 출력입니다.
배우는 순서는 [튜토리얼 8](../tutorial/08-cli.md).

```python
import os
import subprocess
import sys


def helptext(*args):
    env = dict(os.environ, PYTHONIOENCODING="utf-8", COLUMNS="110")
    r = subprocess.run([sys.executable, "-m", "equion", *args], capture_output=True, text=True, encoding="utf-8", env=env)
    print(r.stdout.rstrip())


helptext("--help")
```
<!-- out -->
```text
사용법: equion [-h] [--version] 명령 ...

Equion — 방정식 추정·연립 모델 풀이: 스크립트 실행·검사·정보·새 프로젝트·조립 검사·자료 회차·작업 명령

인자:
  명령
    run        스크립트를 실행한다 — .py는 보고서 폴더(out/), Equion 스크립트 .eqs는 실행 기록(work/run/)
    check      실행 없이 방정식 파일·스크립트·.equion 파일을 검사한다
    info       데이터·워크파일·방정식 파일·보고서 폴더 요약(경로 없으면 실행 환경)
    convert    옛 저장 형식(.eqw·.mmw·.wt·레거시 pickle)과 데이터 파일을 .equion 파일로
    snapshot   프로젝트 폴더의 지금 상태(자료 회차·모형)를 .equion 파일 하나로
    new        새 .equion 파일 · 새 프로젝트 폴더(예시 데이터·방정식·스크립트)
    assemble   프로젝트의 모형을 조립해 검사한다(계산 없이 — 내생·외생·겹친 목표·모르는 변수)
    model      프로젝트의 모형 정의 — equion.toml의 [model.이름]을 더하거나 고친다
    block      프로젝트의 블록 — equion.toml의 [block]에 블록(방정식 파일 하나)을 더하거나 고친다
    group      프로젝트의 묶음 — equion.toml의 [group](이름 붙인 시리즈 묶음 — 분석의 대상)
    view       프로젝트의 보기(VIEWS/*.toml) — 어느 시리즈를 어떤 모양으로 볼지
    milestone  이정표 — 중요한 때의 정의·자료 회차·고정한 기록을 이름으로 묶어 두고, 지금과 견주고, 되돌린다
    bundle     프로젝트 묶어 보내기(zip) · 묶음 열기 — 다른 PC로 옮길 때
    scenario   프로젝트의 시나리오(SCENARIOS/*.toml) — 목록·보기·쓰기·지우기(풀기는 equion sim)
    ident      프로젝트의 항등식을 보이거나(--check) 실측으로 계산해 견준다
    data       프로젝트의 자료 회차 — 목록·원자료 넣기·만들기·바꾸기·차이·영향
    est        식 하나를 추정해 기록을 남긴다(부품 또는 식 글자 — 후보)
    adopt      추정 기록을 부품의 채택 계수로(블록 파일의 줄·채택표를 고치고 바뀜 기록에)
    compare    기록 비교 — 추정 후보(적합·진단·기준·단독 모의) 또는 HS(변수별 RMSPE)
    hs         과거 재현을 풀고 기록을 남긴다(바꿔 끼우기·전후 비교·그때 그대로 다시)
    sim        전망·시나리오를 풀고 기록을 남긴다(가정 세트·보정항·시나리오 파일)
    propose    제안 — 파일을 바꾸기 전에 보여 주기(만들기·목록·보기·적용·버림)
    export     기록의 값·값의 종류·출처를 엑셀로
    work       작업 기록 — 목록·보기·고정·메모·정리
    history    바뀜 기록 — 정의 파일이 누가·언제·어떻게 바뀌었나, 되돌리기
    an         분석 — 등록부의 분석 하나 = 기록 하나(an:) · 목록·남기기
    note       노트 — ```equion 블록을 실행해 결과 구역을 채운다 · 검사
    report     보고서 — 결과만 보내기(명령 블록 없이) · 검사 · 새 기록으로 바꾸기
    script     스크립트(.eqs) — 작업 기록으로 초안 · 같은 일을 하는 Python으로
    guide      Claude(AI)용 모형 작업 안내 · Claude Code 스킬 초안
    serve      작업 프로세스 — Lectern Studio 가 띄운다(JSON 한 줄씩, 규약 판 1~3)
    lectern    옛 Lectern(0.131~0.137)에 등록 — 사이드바에 Equion 탭(install · uninstall · status)

옵션:
  -h, --help   도움말을 보이고 끝낸다
  --version    버전을 보이고 끝낸다

종료 코드: 0 성공 · 1 스크립트 오류 · 2 풀이 실패(--fail-on) · 3 입력 오류 · 130 중단
```

## 종료 코드

| 코드 | 뜻 |
|---|---|
| 0 | 성공 |
| 1 | 스크립트 오류(예외·문법 오류) · `sys.exit(문자열)` |
| 2 | 풀이 실패 조건(`--fail-on`)에 걸림 — 사유는 화면과 manifest의 `fail_reasons` · Equion 스크립트의 `expect --stop`에 걸림 · `--replay`에 다른 단계 |
| 3 | 입력 오류: 파일 없음·방정식 문법·식이 쓴 변수가 자료에 없음·모델 구조·merge 실패·`--set` 값이 매개변수의 형이 아님·잘못된 명령줄 인자 · 프로젝트: 없는 부품·기록·회차, 틀이 맞지 않는 원자료, 쓰기 전 검사에 걸린 정의, 사람이 정할 일(손으로 고친 구역을 건너뛴 `note run`·`report update`, 뒤의 바뀜과 겹친 `history revert`) |
| 130 | Ctrl+C로 중단 |

스크립트의 `sys.exit(n)`(정수)은 그대로 n입니다. 이 약속은 자동화가 기대므로 바꾸지 않습니다(DECISIONS D15).

**`--json`의 오류**: `--json`을 주면 오류도 표준출력에 JSON 하나로 나옵니다(종료 코드는 같다). 사용법 오류에는 `usage`, 예상 못 한 내부 오류(종료 코드 1)에는
`type`·`internal`·`traceback`(끝 몇 줄)이 더 붙습니다. `--json`이 없으면 표준오류에 `equion: 오류: …` 한 줄입니다.

    {"error": {"message": "없는 부품: demand:ZZ (있는 부품: demand:CN, …)", "exit_code": 3, "kind": "input", "kind_ko": "입력 오류"}}

`kind`는 `script`(1) · `check`(2) · `input`(3) · `interrupted`(130). 자동화는 종료 코드를 보고, 0이 아니면 `error`를 읽습니다. 결과가 있는 실패
(조립 문제가 있는 `assemble --json`, 멈춘 `run x.eqs --json`)는 오류 대신 그 결과의 JSON이 나오고 종료 코드가 0이 아닙니다.

## equion run

```python
helptext("run", "--help")
```
<!-- out -->
```text
사용법: equion run [-h] [--smpl S:E] [--set 이름=값] [--params FILE.json] [--out 폴더] [--run-id ID] [--format 목록]
                [--no-report] [--plotlyjs {copy,cdn}] [--fail-on {failed,fallback,partial,never}]
                [--threads N] [-q | -v] [--log FILE] [-i] [--watch] [--interval 초] [--dry-run] [--redact]
                [--from 단계] [--replay run:이름] [--project 폴더] [--json]
                [script]

Python 스크립트(.py)를 실행하거나(스크립트에 넘길 인자는 -- 뒤에), Equion 스크립트(.eqs — 한 줄이 equion 명령 하나)를 프로젝트에서 실행한다. .eqs의 종료
코드: 멈춘 단계의 코드 · expect --stop에 걸리면 2 · --fail-on에 걸리면 2.

인자:
  script                실행할 스크립트(.py · .eqs)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --smpl S:E            새로 여는 워크파일의 기본 표본(예: 2000Q1:2022Q4, @all)
  --set 이름=값            스크립트 매개변수(eqn.params)를 덮는다. 여러 번 쓸 수 있다
  --params FILE.json    매개변수 JSON 파일(--set이 그 위에 덮는다)
  --out 폴더              보고서를 둘 폴더(기본: out)
  --run-id ID           보고서 하위 폴더 이름(기본: 날짜-시각_스크립트이름)
  --format 목록           출력 형식 csv·xlsx·json·html 중 쉼표로(기본: csv,html)
  --no-report           보고서 폴더를 만들지 않는다
  --plotlyjs {copy,cdn}
                        그래프 스크립트: copy(보고서에 넣음, 인터넷 없이 열림·기본) · cdn
  --fail-on {failed,fallback,partial,never}
                        이 상태의 기간이 있으면 종료 코드 2(기본: failed)
  --threads N           BLAS 스레드 수 고정(재현성)
  -q, --quiet           요약 줄과 오류만 보인다
  -v, --verbose         엔진 상세 로그까지 보인다
  --log FILE            실행 로그를 이 파일에도 쓴다
  -i, --interactive     실행 뒤 스크립트 변수를 가진 Python 대화창으로
  --watch               스크립트·입력 파일이 바뀌면 다시 실행한다(Ctrl+C로 끝)
  --interval 초          --watch 확인 간격(기본 1초)
  --dry-run             실행하지 않고 문법·설정만 확인한다
  --redact              공유용 보고서: 작업 폴더·실행 파일 경로·git 브랜치를 빼고 경로를 줄인다
  --from 단계             (.eqs) 이 단계 번호 또는 ## 제목부터(앞 단계는 건너뛴다)
  --replay run:이름       (.eqs) 실행 기록을 그때 그대로 다시 — 단계마다 같음·다름(다르면 종료 코드 2)
  --project, -p 폴더      (.eqs) 프로젝트 폴더(기본: 스크립트에서 위로 equion.toml을 찾는다)
  --json                (.eqs) 결과를 JSON으로
```

- 스크립트는 `.py` 파일. 인코딩 선언(`# -*- coding: cp949 -*-`)과 BOM을 따른다. 스크립트가 작업 폴더를 바꿔도 보고서는 실행한 자리 기준.
- `--run-id`는 `--out` 안의 폴더 이름 하나(경로 구분자·`..`·빈 값 불가). 같은 ID면 이전 보고서를 지우고 다시 쓴다(보고서가 아닌 폴더는 지우지 않음).
- 비밀 값: `eqn.secret("이름")`으로 읽은 값과 이름이 key·token·secret·password 같은 `--set` 값은 보고서·로그에서 `***`로 가린다.
- `-- 인자…`: `--` 뒤는 스크립트의 `sys.argv`로 간다.

## equion check

```python
helptext("check", "--help")
```
<!-- out -->
```text
사용법: equion check [-h] [--data FILE] [--freq {Q,M,A}] [--smpl S:E] [--json] [--strict] [--set 이름=값]
                  [--project 폴더]
                  path

인자:
  path              방정식 파일(.txt) · 스크립트(.py) · Equion 스크립트(.eqs) · .equion 파일(형식과 낡은 결과)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --data FILE       데이터 파일·워크파일 — 변수 존재와 결측 입력까지 검사
  --freq {Q,M,A}    주기(데이터가 없거나 추론이 안 될 때)
  --smpl S:E        결측 입력을 볼 구간(기본: 데이터 전체)
  --json            결과를 JSON으로
  --strict          경고도 실패(종료 코드 3)로 본다(.equion이면 낡은 결과도)
  --set 이름=값        (.eqs) 매개변수도 검사
  --project, -p 폴더  프로젝트 폴더(기본: 스크립트·지금 폴더에서 위로) — 상대 경로는 지금 폴더에서 없으면 이 폴더에서
```

방정식 파일(.txt)은 문법·구조(목표변수 중복·정해지지 않는 변수)·블록, `--data`를 주면 변수 존재와 결측 입력까지, 스크립트(.py)는
Python 문법만 봅니다. 식이 하나도 없는 파일은 오류입니다. 방정식 파일은 UTF-8(BOM 무관), cp949는 경고하고 읽습니다.

## equion info

```python
helptext("info", "--help")
```
<!-- out -->
```text
사용법: equion info [-h] [--freq {Q,M,A}] [--all] [--json] [path]

인자:
  path            경로

옵션:
  -h, --help      도움말을 보이고 끝낸다
  --freq {Q,M,A}  데이터 주기(추론이 안 될 때)
  --all           시리즈별 마지막 관측까지
  --json          결과를 JSON으로
```

경로 없이 부르면 실행 환경(판·플랫폼·BLAS·스레드), 데이터 파일·워크파일·방정식 파일·보고서 폴더면 그 요약.

## 파일 명령 — equion 파일.equion 동작

`.equion` 파일 하나를 대상으로 하는 일입니다(D68). 첫 인자가 `.equion`으로 끝나면 그 파일의 동작으로 읽고, 동작 없이 부르면 개요(`show`)를 보입니다.
결과는 Lectern 문서 모양의 md(첫 줄 제목 · 요약 · 표 캡션은 표 위)이고, `--json`이면 사전 하나, `--charts`면 vega-lite 차트 블록을 넣습니다(차트 자료는
차트 안에, 색은 적지 않는다). `--cite`면 차트를 넣고 표·차트마다 자료 줄을 답니다 — 보고서에 그대로 옮길 글이고, Lectern Studio 가 그 줄로 표가 낡았는지 봅니다. `--out 파일.md`면 화면 대신 그 파일에 씁니다(UTF-8 — 이미 있으면 `--force`). 고치는 동작은 파일의 자물쇠를 쥔 채 읽기 → 고치기 → 한 일(`log`) 한 줄 → 쓰기를 한 번에 합니다. 보는 동작(`show` · `series` ·
`log` · `check` · `compare` · `an`)은 파일을 바꾸지 않습니다. 동작 목록과 선택지는 동작 등록(`equion.workfile.actions`)에서 나오며 화면의 폼과 Claude용 안내의 표도
같은 등록을 봅니다.

```python
helptext("toy.equion", "--help")
helptext("toy.equion", "an", "--help")
```
<!-- out -->
```text
사용법: equion toy.equion [-h] 동작 ...

`.equion` 파일 하나를 대상으로 하는 동작 — 보기·자료·추정·모형·메모

인자:
  동작
    show       보기 — 파일 개요(시리즈·객체·낡은 결과·최근에 한 일) 또는 시리즈·객체 하나
    series     값 보기 — 시리즈 값 표(기간 × 시리즈)
    log        한 일 — 누가·언제·무엇을 했나(명령·결과). --script면 그대로 다시 돌릴 명령 줄
    undo       되돌리기 — 마지막으로 이 파일을 고친 명령 하나를 되돌린다 — 이 PC에서 최근 30일, 50번까지. 누가 한 일인지 함께 보인다 (파일을 고친다)
    redo       되돌린 것 다시 하기 — 되돌린 명령을 다시 한다 — 그 뒤에 새로 고친 것이 없을 때 (파일을 고친다)
    check      검사 — 형식과 낡은 결과(지문이 맞지 않는 추정·풀이)
    import     자료 가져오기 — 자료 파일의 시리즈를 이 파일로 — 같은 이름은 바꾸고, 파일 끝이 더 뒤면 기간을 늘린다 (파일을 고친다)
    genr       시리즈 만들기 — 식으로 시리즈를 만들거나 바꾼다(표본 구간만 — 밖은 그대로) (파일을 고친다)
    smpl       표본 — 추정·풀이·genr의 기본 구간을 정한다(all이면 전체) (파일을 고친다)
    meta       속성 — 시리즈의 이름 · 설명 · 단위 · 출처 · 집계 방식 · 메모를 정한다. 빈 글(--unit=)은 지운다. 선택지가 없으면 지금 속성을 보인다 (파일을
               고친다)
    delete     지우기 — 시리즈나 객체를 지운다 (파일을 고친다)
    est        식 추정 — 식을 추정해 이 파일에 둔다(같은 이름이면 다시 추정) — 결과표와 함께 (파일을 고친다)
    model      모형 만들기 — 모형을 만들거나 고친다 — 추정한 식과 VAR · VECM 을 더하고 항등식을 붙인다 (파일을 고친다)
    scenario   시나리오 — 시나리오를 만들거나 고친다 — 충격·고정·외생 경로·조정항·목표 맞추기 (파일을 고친다)
    solve      풀기 — 모형을 풀어 결과를 별칭 시리즈(Y_0 …)로 둔다 — 과거 재현·시나리오 (파일을 고친다)
    solution   풀이 결과 — 이미 푼 결과를 다시 본다 — solve·forecast 가 낸 것과 같은 표·흐름(다시 풀지 않는다)
    forecast   전망 — 필요하면 기간을 늘리고 외생 경로를 채운 뒤 푼다 (파일을 고친다)
    memo       메모 — 메모(Markdown 글)를 쓴다 — 분석의 설명·판단·할 일 (파일을 고친다)
    graph      그래프 — 그래프 객체를 만들거나 고친다 — 모양·축·값·기준선. 시리즈를 적으면 새로 정하고, 적지 않으면 준 것만 고친다(auto 는 자동으로) (파일을 고친다)
    refresh    다시 계산 — 낡은 식을 다시 추정하고 그것을 쓰는 풀이까지 다시 푼다 — 추정법·표본·공분산·풀이 구간은 처음 계산할 때의 것 그대로 (파일을 고친다)
    title      제목 — 파일의 제목·메모 (파일을 고친다)
    an         분석 — 등록부의 분석 — 요약·단위근·공적분·기초 통계·히스토그램·자기상관·상관·그랜저·VAR·안정성·승수 …
    edit       값 고치기 — 시리즈의 값을 손으로 고친다 — 칸 여럿을 한 번에(하나라도 틀리면 아무것도 고치지 않는다), 풀이 결과는 못 고친다 (파일을 고친다)
    group      그룹 만들기 — 시리즈·식 여럿에 이름을 붙인다 — 상관·Granger·VAR·함께 보기의 대상으로 다시 쓴다(같은 이름이면 바꾼다) (파일을 고친다)
    seas       계절조정 — 계절 성분을 떼어 조정 계열(이름_SA)과 계절 성분(이름_SF)을 만든다 — 표본 안의 관측 구간 (파일을 고친다)
    disagg     낮은 주기 자료 나누기 — 연간 자료를 분기·월로(분기를 월로) 나눠 이 파일에 둔다 — 낮은 주기 값을 정확히 지키면서 지표를 따라 (파일을 고친다)
    wald       Wald 계수 제약 — 계수 제약이 맞는가 — F·카이제곱(추정 때의 공분산 그대로 — 강건 표준오차면 강건 Wald)
    omitted    누락 변수 검정 — 항들을 더하면 설명력이 유의하게 느는가 — F·LR(두 식을 공통 표본에서 다시 추정)
    redundant  불필요 변수 검정 — 식의 항들을 빼도 되는가(계수가 함께 0) — F·LR
    eqview     식의 다른 보기 — 식의 실측·적합·잔차, 재귀 계수, 시차 분포(PDL)
    system     시스템 추정 — 식 여럿을 함께 추정한다(SUR·3SLS·FIML — 오차의 상관과 동시성) — 결과는 시스템 객체로 (파일을 고친다)
    fcsteval   예측 평가 — RMSE·MAE·MAPE·Theil U — 예측이 둘이면 Diebold-Mariano 검정(두 예측의 정확도가 같은가)
    verbs      할 수 있는 일 — 고른 것으로 할 수 있는 일과 그 명령 — 화면의 오른쪽 메뉴·객체 창과 같은 표
    rename     이름 바꾸기 — 시리즈나 객체의 이름을 바꾸고 그 이름을 쓰는 식·항등식·시나리오·그룹·그래프까지 함께 바꾼다(다시 계산하지 않는다) (파일을 고친다)
    compare    다른 파일과 견주기 — 다른 작업 파일과 견준다 — 한쪽에만 있는 것, 값이 다른 시리즈, 다른 식(계수까지)과 모형. 어느 파일도 고치지 않는다
    var        VAR 추정 — VAR 를 추정해 이 파일에 둔다(같은 이름이면 다시 추정) — 모형에 넣을 수 있고 충격반응 · 분산분해 · 전망은 varview 로 (파일을
               고친다)
    vecm       VECM 추정 — VECM(Johansen)을 추정해 이 파일에 둔다(같은 이름이면 다시 추정) — 모형에 넣을 수 있고 충격반응 · 분산분해 · 전망은 varview
               로 (파일을 고친다)
    ecm        오차수정모형 — 오차수정모형을 추정해 장기식과 단기식을 식으로 둔다 — 단기식을 모형에 넣는다. 장기식이 바뀌면 단기식의 균형 오차도 다시 만든다(refresh)
               (파일을 고친다)
    varview    VAR · VECM 의 다른 보기 — 저장해 둔 VAR · VECM 의 충격반응 · 예측오차 분산분해 · 전망 · 시차 고르기 · Granger · 안정성(파일을
               고치지 않는다)

옵션:
  -h, --help   도움말을 보이고 끝낸다

예:
  equion toy.equion show eq_cn
  equion toy.equion series Y CN --last 8
  equion toy.equion log --script
  equion toy.equion undo
  equion toy.equion redo
  equion toy.equion check
  equion toy.equion import 새자료.xlsx --names CPI
  equion toy.equion genr "YD = Y - G"
  equion toy.equion smpl 1990Q1 2019Q4
  equion toy.equion meta CN --unit 조원 --desc 민간소비
  equion toy.equion delete TMP eq_old
  equion toy.equion est eq_cn "CN c Y CN(-1)"
  equion toy.equion model m --add eq_cn --add eq_i --identity "Y = CN + I + G"
  equion toy.equion scenario m high_g --shock G=+10%@2015Q1:2019Q4
  equion toy.equion solve m --start 2010Q1 --end 2019Q4
  equion toy.equion solution m --scenario high_g
  equion toy.equion forecast m 2020Q1 2021Q4 --exog-fill last
  equion toy.equion memo note "소비함수는 2SLS로"
  equion toy.equion graph g_y Y CN R --transform yoy --set "R=right level" --title 국민소득
  equion toy.equion refresh
  equion toy.equion title "소비함수 점검" --note "2026년 1분기 자료"
  equion toy.equion an unitroot CN Y --trend ct
  equion toy.equion edit CN=812.3@2019Q4 "Y=1900 1912.5@2019Q3"
  equion toy.equion group g_dem CN I G
  equion 월.equion seas IP --model multiplicative
  equion 나라.equion disagg 연.equion Y --name Y_AQ --indicator Y
  equion toy.equion wald eq_cn "c(2)+c(3)=1"
  equion toy.equion omitted eq_cn "R(-1)"
  equion toy.equion redundant eq_cn "CN(-1)"
  equion toy.equion eqview eq_cn --what recursive
  equion 나라.equion system sys1 --add eq_cp --add eq_i --method 3sls
  equion 나라.equion fcsteval Y Y_0 Y_1 --start 2015Q1 --end 2019Q4
  equion 나라.equion verbs Y CP I
  equion toy.equion rename CN CONS
  equion toy.equion compare toy-2.equion
  equion toy.equion var v1 "dlog(Y)" R --lags 2
  equion toy.equion vecm k1 RL R --rank 1
  equion toy.equion ecm ecm_cn "log(CN)" "log(Y)" --lags 1
  equion toy.equion varview v1 --what irf --periods 12
사용법: equion toy.equion an [-h] 분석 ...

등록부의 분석 — 요약·단위근·공적분·기초 통계·히스토그램·자기상관·상관·그랜저·VAR·안정성·승수 …

예: equion toy.equion an unitroot CN Y --trend ct

인자:
  분석
    summary      요약 — 구간·결측·끝 값·단위·값의 종류 표, 수준 차트
    unitroot     단위근 — 시리즈 × ADF·KPSS·판단 표
    coint        공적분 — 순위 검정 표
    diag         식 진단 — 진단 검정 표·Chow·CUSUM 차트
    stability    동태 안정성 — 고윳값 표·판정
    multipliers  충격 승수 — 기간별 반응 표·차트
    ecm          오차수정모형 — 장기식·조정 속도·반감기·단기식
    var          VAR — 계수·시차 고르기·Granger·안정성 표, 충격반응 차트
    vecm         VECM — α·β·Γ 표
    stats        기술 통계 — 시리즈마다 관측치·평균·표준편차·사분위·왜도·첨도·Jarque-Bera 표
    hist         히스토그램 — 구간별 도수·비율·정규 기대도수 표, 막대 차트
    acf          자기상관 — 시차별 자기상관·편자기상관·Q·p값 표, 막대 차트(95% 한계)
    corr         상관 — 상관 행렬·p값·공분산·쌍마다 표, 색 격자(둘이면 산점도)
    xcorr        교차상관 — 시차별 교차상관 표, 막대 차트(95% 한계)
    granger      Granger 인과 — 원인 → 결과마다 F·p값 표, p값 행렬
    fevd         분산분해 — 반응 변수마다 기간별 분산분해(%) 표·차트
    convert      주기 변환 — 변환한 값 표·차트
    stochastic   확률적 모의 — 변수마다 평균·표준편차·5·50·95% 표, 평균과 90% 띠 차트

옵션:
  -h, --help     도움말을 보이고 끝낸다
```

새 파일은 `equion new 파일.equion`(자료 파일에서 `--data`, 빈 파일은 `--freq · --start · --end`), 프로젝트 폴더의 지금 상태(자료 회차 · 모형)를
파일 하나로 내려면 `equion snapshot 파일.equion -p 폴더`입니다.

```python
helptext("snapshot", "--help")
```
<!-- out -->
```text
사용법: equion snapshot [-h] [--project 폴더] [--model 모형] [--title 글] [--force] [--json] path

인자:
  path              만들 파일(파일.equion)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --model 모형        넣을 모형(여러 번 — 기본: equion.toml [hs] model)
  --title 글         파일 제목(기본: 프로젝트 이름 — 자료 회차)
  --force           있는 파일을 덮는다
  --json            결과를 JSON으로
```

## equion new · equion convert

```python
helptext("new", "--help")
helptext("convert", "--help")
```
<!-- out -->
```text
사용법: equion new [-h] [--data 파일] [--example 이름] [--freq {Q,M,A}] [--start 기간] [--end 기간] [--title 글]
                [--json] [--template {script,project,desk}] [--bare] [--force]
                [path]

인자:
  path                  만들 .equion 파일(파일.equion) 또는 폴더 — .equion 은 빼도 된다: 자료에서 이름을 정한다(예제
                        macro_q·macro_m·macro_a → 나라·월·연, 자료 파일 → 그 이름, 빈 파일 → 모형, 있으면 -2)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --data 파일             (.equion) 자료 파일(xlsx·csv)에서 — 첫 열이 시점
  --example 이름          (.equion) 예제 자료에서(설명·단위 포함) — macro_q·macro_m·macro_a(가상 나라) · toy_q·toy_a·toy_m ·
                        klein_like
  --freq {Q,M,A}        (.equion) 자료 없이 만들 때 주기(또는 자료 주기를 직접)
  --start 기간            (.equion) 자료 없이 만들 때 처음 기간
  --end 기간              (.equion) 자료 없이 만들 때 끝 기간
  --title 글             (.equion) 제목
  --json                (.equion) 결과를 JSON으로
  --template {script,project,desk}
                        (폴더) script: 스크립트 예시(기본) · project: 블록·모형 조립 프로젝트(equion.toml — 옛 이름 desk)
  --bare                (폴더) 예시 없이 빈 뼈대만(script)
  --force               있는 .equion 파일을 덮는다 · 비어 있지 않은 폴더에도 쓴다(같은 이름 파일을 덮음)
사용법: equion convert [-h] [--allow-pickle] [--name NAME] src dst

인자:
  src             원본: 워크파일 폴더(.eqw/·.mmw/) · .wt/ 번들 · 레거시 pickle 파일 · 데이터 파일(xlsx·csv)
  dst             만들 파일(확장자가 없으면 .equion을 붙인다 — .eqw로 끝나면 옛 폴더). 있으면 덮지 않는다

옵션:
  -h, --help      도움말을 보이고 끝낸다
  --allow-pickle  레거시 pickle을 연다(열 때 코드가 실행될 수 있음 — 믿을 수 있는 파일만)
  --name NAME     워크파일 이름
```

## equion assemble · equion ident

프로젝트 폴더(`equion.toml` — [파일 형식](formats.md#프로젝트equiontoml))에서 씁니다. 예제 프로젝트는 `equion new 폴더 --template project`.

```python
helptext("assemble", "--help")
helptext("ident", "--help")
```
<!-- out -->
```text
사용법: equion assemble [-h] [--project 폴더] [--json] [model]

인자:
  model             모형 또는 블록 이름(기본: equion.toml [hs] model)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
사용법: equion ident [-h] [--check] [--range S:E] [--tol TOL] [--strict] [--project 폴더] [--json] part

인자:
  part              항등식 이름 블록:목표(예: demand:Y)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --check           실측으로 좌변·우변을 계산해 견준다
  --range S:E       검사 구간(기본: 자료 전체)
  --tol TOL         허용오차(|차이| ≤ tol·max(1,|좌변|), 기본 1e-6)
  --strict          어긋나면 실패(종료 코드 3)로 본다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
```

`assemble`은 계산 없이 모형(또는 블록 하나)의 구조를 봅니다 — 조립(모형 안의 모형·블록·뺀 식), 내생·외생과 외생 자료의 끝, 블록 사이 연결,
풀이 블록, 문제(한 모형에 같은 목표변수가 둘 · 자료에도 없고 어떤 식도 정하지 않는 변수 · 블록 파일의 문법 오류 — 파일:줄과 함께).
문제가 있으면 종료 코드 3입니다. `ident`는 항등식 하나를 보이고(쓰는 모형 포함), `--check`면 실측으로 좌변과 우변을 계산해 견줍니다
(어긋나도 0, `--strict`면 3).

## equion data

자료 정의와 자료 회차를 쓰는 프로젝트(`[data] series` — [파일 형식](formats.md#자료-정의seriestomlderivedtxt와-자료-회차workdata))에서 씁니다.

```python
helptext("data", "--help")
helptext("data", "add", "--help")
```
<!-- out -->
```text
사용법: equion data [-h] 동작 ...

인자:
  동작
    list      자료 회차 목록(* 지금 회차)
    add       원자료 파일을 DATA/raw/에 넣는다(받은 그대로 — --source로 출처를 그 파일로)
    build     원자료를 정의대로 읽어 새 자료 회차를 만든다(같은 내용이면 만들지 않음)
    inbox     받은 원자료(DATA/raw/inbox/) — 파일마다 짝지을 출처와 틀 검사(미리보기)
    preview   원자료 파일을 미리 본다 — 읽은 그대로의 줄과 그 틀로 읽어 본 결과(쓰지 않는다)
    define    자료 정의 쓰기 — series.toml에 출처(불러오기 틀)와 시리즈를 더하거나 고친다
    use       지금 자료 회차를 바꾼다(equion.toml [data] vintage)
    diff      두 회차의 차이 — 새·없어진 시리즈, 새 기간·개정
    impact    회차를 바꾸면 영향받는 식·모형(다시 계산하지 않음)

옵션:
  -h, --help  도움말을 보이고 끝낸다
사용법: equion data add [-h] [--project 폴더] [--json] [--source 출처] [--as 이름] [--note 메모] file

인자:
  file              넣을 파일(csv·xlsx — 엑셀 97-2003 .xls는 .xlsx로 저장해서)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
  --source 출처       series.toml의 [source.출처]가 이 파일을 읽게(틀이 맞을 때만)
  --as 이름           DATA/raw/에 둘 이름(기본: 파일 이름)
  --note 메모         출처 메모(옆 파일 *.source.toml에)
```

| 동작 | 하는 일 | 종료 코드 |
|---|---|---|
| `list` | 회차 목록 — `*`가 지금 회차 | 0 |
| `add 파일 [--source 이름]` | 원자료를 `DATA/raw/`에 넣는다. `--source`면 그 틀로 먼저 읽어 보고 맞을 때만 넣고 출처를 고친다 | 틀이 맞지 않으면 3(아무것도 바꾸지 않음) |
| `build [--use]` | 정의대로 새 회차를 만든다 — 같은 내용이면 만들지 않고 그 회차를 알린다. 지금 회차는 `--use`일 때만 바뀐다 | 정의·원자료 문제면 3 |
| `use 회차` | 지금 회차를 바꾼다(`equion.toml [data] vintage`, 주석은 그대로) | 없는 회차면 3 |
| `diff [A B]` | 두 회차의 차이 — 새·없어진 시리즈, 시리즈마다 새 기간과 개정(처음·끝 기간, 최대 차이%). 기본은 지금 회차 → 가장 새 회차 | 0 |
| `impact [A B]` | 바뀐 시리즈를 쓰는 식과 모형 — 다시 계산하지는 않는다 | 0 |
| `inbox` | 받은 상자(`DATA/raw/inbox/`)의 파일마다 짝지을 출처와 틀 검사 — 미리보기(아무것도 넣지 않는다). 넣기는 `build --inbox ask·auto` | 짝이 없거나 틀이 맞지 않는 파일이 있으면 3 |
| `preview 파일 [--sheet] [--header-row] [--time-col] … [--column 열 --convert·--seas]` | 원자료를 미리 본다 — 읽은 그대로의 앞쪽 줄과 그 틀로 읽어 본 결과(쓰지 않는다). `.xls`는 `xlrd`가 있을 때만 | 읽지 못하는 파일 3 |
| `define 출처 [--file 파일] [--series 이름=열]… [--set 이름.키=값]… [틀 선택지] [--replace]` | 자료 정의 쓰기 — `series.toml`의 `[source.출처]`(불러오기 틀)와 시리즈를 더하거나 고친다(주석은 그대로). 다른 열로 바꾸는 것은 `--replace`일 때만 | 틀·열이 맞지 않으면 3 |

있는 파일을 가리키는 상대 경로(`add`·`preview`·`define --file`)는 지금 폴더에서 먼저, 없으면 프로젝트 폴더에서 찾습니다.
자료 파일 하나(`[data] file`)를 쓰는 프로젝트에서는 3입니다. 흐름은 [R49](../howto/data.md#r49-원자료에서-자료-회차로--넣기만들기차이바꾸기).

## 정의 쓰기 — model · block · group · view · scenario

정의(`equion.toml`의 `[model.*]`·`[block]`·`[group]`, 블록 파일, `VIEWS/`, `SCENARIOS/`)를 명령으로 더하거나 고칩니다. 쓰기 전에 검사하고(틀리면
아무것도 쓰지 않고 3), 주석과 차례는 그대로 두며, 고친 것은 바뀜 기록에 남습니다(누가·명령 — 되돌리기는 `history revert`). 손으로 고쳐도 되지만
명령으로 쓰면 검사와 기록이 함께 됩니다(편집기로 고친 것은 다음 명령 때 '바깥' 바뀜으로 남는다).

```python
helptext("model", "define", "--help")
helptext("block", "add", "--help")
helptext("scenario", "define", "--help")
```
<!-- out -->
```text
사용법: equion model define [-h] [--blocks 블록들] [--include 모형들] [--exclude 식들] [--desc 글] [--project 폴더]
                         [--json]
                         name

인자:
  name              모형 이름(없으면 새로 만든다)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --blocks 블록들      블록 이름들(쉼표로 — 빈 글이면 지운다)
  --include 모형들     끼울 모형들(쉼표로)
  --exclude 식들      뺄 식들(블록:목표, 쉼표로 — 그 목표는 외생이 된다)
  --desc 글          설명
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
사용법: equion block add [-h] [--desc 글] [--from 블록:목표] [--project 폴더] [--json] name 식

인자:
  name              블록 이름
  식                 식 한 줄(예: "M2 c Y RL" — # 뒤는 설명)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --desc 글          설명
  --from 블록:목표      이 식을 옮긴다(원래 줄과 채택표의 줄을 뺀다)
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
사용법: equion scenario define [-h] [--desc 글] [--base 가정] [--addfactors 보정항] [--model 모형]
                            [--shock 변수=크기[%][@처음[:끝]]] [--addfactor 블록:목표=값[@처음[:끝]]] [--clear]
                            [--project 폴더] [--json]
                            이름

인자:
  이름                    시나리오 이름(없으면 새로)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --desc 글              설명(빈 글이면 지움)
  --base 가정             가정 세트(ASSUMPTIONS/이름.csv)
  --addfactors 보정항      보정항(ADDFACTORS/이름.toml)
  --model 모형            풀 모형
  --shock 변수=크기[%][@처음[:끝]]
                        외생 충격 — POIL=+20%(끝까지) · R=+0.5@start:start+3 · WY=-2%@2026Q1:2026Q4 (여럿이면 거듭)
  --addfactor 블록:목표=값[@처음[:끝]]
                        식 보정 — demand:CN=-0.2@start:start+3 (여럿이면 거듭)
  --clear               충격과 식 보정을 모두 지우고 준 것만 둔다
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더)
  --json                결과를 JSON으로
```

| 명령 | 하는 일 | 종료 코드 |
|---|---|---|
| `model define 이름 [--blocks a,b] [--include 모형] [--exclude 블록:목표] [--desc 글]` | 모형을 더하거나 고친다 — 준 것만 바꾼다(빈 글은 지운다). 그 모형에 없는 식의 `--exclude`는 쓰기 전에 거절 | 모르는 블록·모형·식 3 |
| `block define 이름 [--file 파일] [--desc 글]` | 블록을 `[block]`에 더한다 — 파일이 없으면 빈 블록 파일(기본 `EQUATIONS/<이름>.txt`)도 만든다 | 3 |
| `block add 블록 "식" [--desc 글] [--from 블록:목표]` | 블록 파일에 식 한 줄. 문법 · 한 블록에 같은 목표 둘 · 자료에 없는 시리즈를 쓰기 전에 본다. `--from`이면 그 식을 옮긴다(원래 줄과 채택표의 줄을 뺀다 — 개별 식을 모형의 블록으로) | 3 |
| `block remove 블록:목표` | 블록 파일에서 그 식의 줄을 뺀다 — 채택표의 그 줄도 | 없는 부품 3 |
| `group list` · `group define 이름 --series A,B [--transform dlog] [--desc 글]` · `group remove 이름` | 묶음(이름 붙인 시리즈 묶음 — 분석의 대상). 자료에 없는 시리즈는 거절. 지워도 시리즈·기록은 그대로 | 3 |
| `view list` · `view define 이름 [--series Y,CN] [--show level·qoq·yoy·annual·diff] [--title 글] [--range S:E]` | 보기(`VIEWS/<이름>.toml` — 어느 시리즈를 어떤 모양으로 볼지, 계산의 입력이 아니다). 풀 수 없는 구간은 거절 | 3 |
| `scenario list` · `scenario show 이름` | 시나리오 목록(읽지 못하는 파일은 그 파일만 '읽지 못함') · 충격과 식 보정 | 없는 시나리오 3 |
| `scenario define 이름 [--base 가정] [--addfactors 보정항] [--model 모형] [--shock …]… [--addfactor …]… [--clear] [--desc 글]` | 시나리오 파일(`SCENARIOS/<이름>.toml`)을 쓴다. 충격 `변수=크기[%][@처음[:끝]]`(예 `POIL=+20%` · `R=+0.5@start:start+3`), 식 보정 `블록:목표=값[@처음[:끝]]`. `--shock`·`--addfactor`를 주면 그 목록을 통째로 바꾼다. 전망 구간 밖·거꾸로인 기간, 항등식에 준 식 보정, 항등식이 푸는 변수에 준 충격은 거절. 기간 일부가 구간 밖이거나 추정식의 내생변수에 준 충격(그 식의 보정항으로 — %가 아니라 그 수만큼)은 `!`로 알린다 | 3 |
| `scenario remove 이름` | 시나리오 파일을 지운다(바뀜 기록에 남는다 — 푼 기록은 그대로) | 없는 시나리오 3 |

풀기는 `equion sim 시나리오`. 흐름은 [R61](../howto/forecast.md#r61-시나리오를-명령으로-쓰기--충격-표) · 식 한 줄 더하기는 [가이드 4](../guide/04-equations.md).

## 작업 명령 — est · adopt · compare · hs · sim

프로젝트 폴더에서 씁니다. 계산은 할 때마다 작업 기록(`work/<종류>/<이름>/` — [파일 형식](formats.md#작업-기록work))을 남기고, 출력은 짧은 글
(기본 — 끝 줄에 기록 이름) 또는 `--json`입니다. 없는 부품·기록, 이름 겹침, 조립 문제는 종료 코드 3입니다.

```python
helptext("est", "--help")
helptext("hs", "--help")
helptext("sim", "--help")
```
<!-- out -->
```text
사용법: equion est [-h] [--project 폴더] [--json] [--as 이름] [--for 부품] [--method {auto,ls,tsls}] [--smpl S:E]
                [--sim] [--cov COV] [--adopted] [--adopt {never,if_pass,all}]
                [부품|식]

인자:
  부품|식                  부품 블록:목표(블록 파일의 그 줄) 또는 식 글자(예: "CN c Y CN(-1)") — --adopted면 모형·블록

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더)
  --json                결과를 JSON으로
  --as 이름               기록 이름(기본: 목표변수_0001 …)
  --for 부품              어느 부품의 후보인지(목표가 같은 식이 여럿일 때)
  --method {auto,ls,tsls}
                        추정법(기본 auto — @inst가 있으면 tsls)
  --smpl S:E            표본(상대 기간 가능 — 1990Q1:last)
  --sim                 식 하나의 동태 모의([hs] range, 다른 변수는 실측)와 RMSPE
  --cov COV             계수 공분산(white · hac …)
  --adopted             모형(기본 [hs] model)의 추정식을 모두 지금 자료로 다시 추정
  --adopt {never,if_pass,all}
                        --adopted의 채택 정책(기본 never — 기록만, if_pass — 판단 기준을 통과한 식만)
사용법: equion hs [-h] [--project 폴더] [--json] [--range S:E] [--mode {dynamic,static,fit}] [--swap 부품=값]
               [--vs hs:이름] [--as 이름] [--replay hs:이름] [--mce {fair-taylor,stacked,no}]
               [모형|블록]

인자:
  모형|블록                 모형 또는 블록(기본: [hs] model)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더)
  --json                결과를 JSON으로
  --range S:E           구간(기본: [hs] range — 상대 기간 가능)
  --mode {dynamic,static,fit}
                        풀이 방식(기본: [hs] mode)
  --swap 부품=값           파일을 바꾸지 않고 바꿔 끼우기 — 값은 est:기록(그 계수) 또는 식 글자(여러 번)
  --vs hs:이름            견줄 HS 기록 — 변수별 RMSPE 전후
  --as 이름               기록 이름(기본 hs_0001 …)
  --replay hs:이름        그 기록의 조립 명세로 그대로 다시(지금 파일과 무관)
  --mce {fair-taylor,stacked,no}
                        선행변수 풀이 — 모형 일관 기대(기본 [hs] mce, 없으면 선행 값에 실측)
사용법: equion sim [-h] [--project 폴더] [--json] [--model 모형] [--range S:E] [--vintage 회차] [--vs sim:이름]
                [--as 이름] [--mode {dynamic,static}] [--mce {fair-taylor,stacked,no}]
                [시나리오 ...]

인자:
  시나리오                  base(기준선) 또는 SCENARIOS/의 이름(여럿이면 하나씩, 기본 base)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더)
  --json                결과를 JSON으로
  --model 모형            모형(기본: 시나리오 → [forecast] → [hs] model)
  --range S:E           전망 구간(기본 [forecast] range, 없으면 next:8)
  --vintage 회차          다른 자료 회차로(지금 회차는 그대로)
  --vs sim:이름           견줄 전망 기록 — 연간 증가율 전후
  --as 이름               기록 이름(시나리오가 하나일 때, 기본 연-월_시나리오)
  --mode {dynamic,static}
                        풀이 방식(기본 [forecast] mode, 없으면 dynamic)
  --mce {fair-taylor,stacked,no}
                        선행변수 풀이 — 모형 일관 기대(기본 [forecast] mce, 없으면 선행변수가 있을 때 fair-taylor)
```

| 명령 | 하는 일 |
|---|---|
| `est 부품` · `est "식" [--as 이름] [--for 부품]` | 식 하나 추정 → 계수·적합 통계·진단·판단 기준(`[criteria]`)·알아서 한 것. 식 글자는 목표가 같은 부품의 후보가 된다. `--sim`이면 식 하나의 동태 모의(다른 변수는 실측)와 RMSPE |
| `est --adopted [모형] --adopt never·if_pass·all` | 모형의 추정식을 블록 파일 글자 그대로 지금 자료로 다시 추정(새 기록) — `if_pass`는 기준을 통과한 식만 새 계수로 채택하고 걸린 식은 옛 계수(표시) |
| `adopt est:이름 [--part 부품]` | 채택 — 채택표와 블록 파일의 그 줄을 고치고 바뀜 기록에. 그 뒤 모형은 이 계수로 푼다 |
| `compare 기록… · --target 변수 · --part 부품` | 추정 후보 표(종속변수·표본이 다르면 경고) 또는 HS 기록의 변수별 RMSPE |
| `hs [모형·블록] [--swap 부품=est:이름·"식"] [--vs hs:이름]` | 과거 재현 기록 — 바꿔 끼우기(파일은 그대로, 기록이면 그 계수)·전후 비교 |
| `hs --replay hs:이름` | 그 기록의 조립 명세로 그때 그대로 다시(지금 파일·회차와 무관) — 원래 해와 견준 결과를 새 기록에 |
| `sim [시나리오…] [--range next:8] [--vintage 회차] [--vs sim:이름]` | 전망·시나리오 기록 — 가정 세트·보정항·시나리오 파일로, 시나리오면 기준선과의 차이도 |

## 제안·내보내기·기록 — propose · export · work · history

```python
helptext("propose", "new", "--help")
helptext("export", "--help")
helptext("work", "--help")
helptext("history", "--help")
```
<!-- out -->
```text
사용법: equion propose new [-h] [--project 폴더] [--json] [--title TITLE] [--why WHY] [--part 부품=값]
                        [--file 경로=새파일] [--preview 기록]
                        [이름]

인자:
  이름                제안 이름(기본 p1, p2 …)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
  --title TITLE     제목
  --why WHY         까닭(근거 기록 이름을 넣는다)
  --part 부품=값       식 바꾸기 — 값은 est:기록(그 식으로 바꾸고 채택) 또는 식 글자
  --file 경로=새파일     파일 통째로 — 프로젝트 안 경로=새 내용 파일
  --preview 기록      미리 계산한 기록(hs:… · sim:… · est:…)
사용법: equion export [-h] [--project 폴더] [--json] --xlsx 파일 기록 [기록 ...]

인자:
  기록                est:… · hs:… · sim:… · data:회차

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
  --xlsx 파일         만들 엑셀 파일(.xlsx — 프로젝트 기준 경로)
사용법: equion work [-h] 동작 ...

인자:
  동작
    list      기록 목록(새것이 아래)
    show      기록 하나 — 짧은 글(--md면 카드 summary.md)
    pin       고정(정리에서 빠진다)
    unpin     고정 풀기
    memo      메모(기록은 그대로, marks.json에)
    clean     정리 — 고정·채택·참조되지 않은 기록(기본은 목록만, --yes면 지움). 실행 기록(run:)과 그 단계의 기록은 남긴다 — 실행 기록은 --kind run일 때만

옵션:
  -h, --help  도움말을 보이고 끝낸다
사용법: equion history [-h] 동작 ...

인자:
  동작
    list      바뀜 목록(새것이 아래)
    show      바뀜 하나 — 파일과 차이
    revert    그 바뀜 하나만 되돌린다 — 뒤에 같은 파일이 또 바뀌었으면 그 바뀜의 차이만 물린다(겹치면 멈춤, 이것도 바뀜 기록에 남는다)

옵션:
  -h, --help  도움말을 보이고 끝낸다
```

`propose new`는 파일을 바꾸지 않고 바꿀 내용·까닭·미리 계산한 기록을 `work/proposals/<이름>/`에 남기고, `propose apply`가 바꿉니다(만든 뒤 그 파일이
바뀌었으면 낡음 — `--force`). `propose drop`은 버리되 기록은 남깁니다. `work clean`은 고정·채택·다른 기록이나 제안이 가리키는 기록을 빼고 지울
목록만 보이고, `--yes`일 때 지웁니다. `history`는 정의 파일의 바뀜(누가·명령·전후·차이 — 명령 밖의 고침은 '바깥')을 보이고 되돌립니다.

`history revert h…`는 **그 바뀜 하나만** 물립니다 — 그 바뀜의 차이만 지금 내용에서 거꾸로 적용하고 뒤의 바뀜은 그대로 둡니다. 뒤의 바뀜이 같은 줄
(TOML이면 같은 키)을 고쳤으면 아무것도 쓰지 않고 겹친 파일과 뒤의 바뀜을 알리며 **종료 코드 3**입니다. `--force`면 그 파일을 그 바뀜 앞 내용으로
통째로 씁니다(뒤의 바뀜도 그 파일에서 함께 물린다 — 메모에 남는다). `--file 경로`는 그 바뀜이 고친 파일 가운데 그것만.

## 분석·노트·보고서 — an · note · report

분석의 이름·대상·옵션·도움말은 등록부(`eqn.registry`)에서 나옵니다 — 분석 하나 = 명령 하나 = 기록 하나(`an:`) = md 카드 하나(D37).

```python
helptext("an", "list")
helptext("an", "unitroot", "--help")
helptext("note", "run", "--help")
helptext("report", "add", "--help")
```
<!-- out -->
```text
[an list] 분석 23
  summary      요약       시리즈 · 묶음 · 식(log(Y) 등)       만드는 것 —
  unitroot     단위근      시리즈 · 묶음 · 식(log(Y) 등)       만드는 것 —
  coint        공적분      묶음 · 식(log(Y) 등)             만드는 것 —
  diag         식 진단     부품(블록:목표) · 추정 기록            만드는 것 —
  fcsteval     예측 평가    기록 여럿                        만드는 것 —
  split        요인 나누기   기록 여럿                        만드는 것 —
  stability    동태 안정성   모형                           만드는 것 —
  multipliers  충격 승수    모형                           만드는 것 —
  seas         계절조정     시리즈                          만드는 것 시리즈 정의(series.toml)
  genr         파생       이름 = 식                       만드는 것 파생식(derived.txt)
  ecm          오차수정모형   식(log(Y) 등)                  만드는 것 식 후보(est:)
  var          VAR      묶음 · 식(log(Y) 등)             만드는 것 식 후보(est:)
  vecm         VECM     묶음 · 식(log(Y) 등)             만드는 것 식 후보(est:)
  system       시스템 추정   블록                           만드는 것 식 후보(est:)
  stats        기술 통계    시리즈 · 묶음 · 식(log(Y) 등)       만드는 것 —
  hist         히스토그램    시리즈 · 식(log(Y) 등)            만드는 것 —
  acf          자기상관     시리즈 · 식(log(Y) 등)            만드는 것 —
  corr         상관       묶음 · 식(log(Y) 등)             만드는 것 —
  xcorr        교차상관     식(log(Y) 등)                  만드는 것 —
  granger      Granger 인과 묶음 · 식(log(Y) 등)             만드는 것 —
  fevd         분산분해     묶음 · 식(log(Y) 등)             만드는 것 —
  convert      주기 변환    시리즈 · 묶음 · 식(log(Y) 등)       만드는 것 —
  stochastic   확률적 모의   모형                           만드는 것 —
  옵션·예: equion an <분석> --help
사용법: equion an unitroot [-h] [--project 폴더] [--json] [--trend {n,c,ct}] [--lags LAGS] [--ic {bic,aic}]
                        [--maxlag MAXLAG] [--smpl S:E] [--as 이름] [--note 노트]
                        대상

단위근: ADF(귀무: 단위근)와 KPSS(귀무: 정상)를 함께 — 둘이 다르면 '엇갈림'. 결과: 시리즈 × ADF·KPSS·판단 표

인자:
  대상                시리즈 · 묶음 · 식(log(Y) 등)

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
  --trend {n,c,ct}  결정항 — n 없음 · c 상수 · ct 상수+추세 (기본 c)
  --lags LAGS       ADF 시차 수(없으면 정보기준으로)
  --ic {bic,aic}    시차를 고르는 정보기준 (기본 bic)
  --maxlag MAXLAG   고를 때의 최대 시차
  --smpl S:E        표본(상대 기간 가능 — 1990Q1:last)
  --as 이름           기록 이름(기본 unitroot_0001 …)
  --note 노트         그 노트 끝에 명령 블록과 결과 구역을 더한다

예: equion an unitroot core --trend ct
사용법: equion note run [-h] [--project 폴더] [--json] [--block n] [--stale] [--force] 노트

인자:
  노트

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더)
  --json            결과를 JSON으로
  --block n         그 블록만(Python 블록은 이것으로만 돈다)
  --stale           낡았거나 아직 실행 안 한 블록만
  --force           손으로 고친 결과 구역도 덮는다
사용법: equion report add [-h] [--project 폴더] [--json] [--rows A,B] [--show {level,qoq,yoy,diff}] [--annual]
                       [--digits n] [--title TITLE] [--chart] [--under 제목] [--key 이름] [--force]
                       보고서 기록[#표]

인자:
  보고서
  기록[#표]                sim:… · hs:… · est:… · an:…#2(분석의 표 번호)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더)
  --json                결과를 JSON으로
  --rows A,B            행(시리즈·변수) — 쉼표로
  --show {level,qoq,yoy,diff}
                        보이기(전망 — 수준·전기비·전년동기비·기준선 대비)
  --annual              연간(전망)
  --digits n            소수점 자리(기본: 전망 1 · 그 밖 3)
  --title TITLE         표 제목(번호는 저절로)
  --chart               차트도(자료는 보고서 옆 _data/로 복사)
  --under 제목            이 제목 아래 끝에(예: "## 전망") — 없으면 맨 끝
  --key 이름              구역 이름 — 같은 이름의 구역이 있으면 그 자리에서 이 기록으로 바꾼다(스크립트)
  --force               (--key) 손으로 고친 구역도 덮는다
```

| 명령 | 하는 일 | 종료 코드 |
|---|---|---|
| `an <분석> <대상> [옵션] [--smpl S:E] [--as 이름] [--note 노트]` | 분석 하나 → 짧은 글 + 기록. `--note`면 그 노트 끝에 명령 블록과 결과 구역 | 대상·옵션 문제 3 |
| `an keep an:이름 [--as 이름] [--replace]` | 계절조정 → `series.toml`의 새 시리즈(`made_by`), 파생 → `derived.txt` 한 줄, ECM·VAR·VECM·시스템 → 식 후보(`est:` — 계수 그대로) | 보는 분석이면 3 |
| `note run 노트 [--block n] [--stale] [--force]` | 블록을 실행해 결과 구역을 채운다(블록마다 새 기록). 손으로 고친 구역은 덮지 않고 건너뛴다(`--force`일 때만 덮는다 — 다른 블록은 돈다) | 블록의 명령이 실패하면 1 · 허용 안 된 줄이 있거나 손으로 고친 구역을 건너뛰었으면 3 |
| `note check 노트…` | 실행하지 않고 — 실행 안 함·없는 기록·낡음(기록 없는 블록도 — 실행 때의 자료 회차·정의 파일과 지금을 견준다)·손으로 고침·허용 안 된 명령 | 허용 안 된 명령이 있으면 3 |
| `note add 노트 [--line 명령]… [--record 기록] [--title 글]` | 노트 끝에 명령 블록을 더한다 — `--line`은 블록의 명령 줄(여럿이면 거듭), `--record`면 그 기록의 명령과 카드를 결과 구역으로. 노트가 없으면 새로(`--title`) | 노트가 부를 수 없는 명령 3 |
| `report new 이름 [--title] [--from 보고서]` | 새 보고서(틀) — `--from`이면 복사하고 구역마다 바꿔 낄 기록을 제안 | 0 |
| `report add 보고서 기록[#표] [--rows] [--show level·qoq·yoy·diff] [--annual] [--digits] [--chart] [--under 제목]` | 보고서로 보내기 — 결과만(명령 블록 없이) | 없는 행·기록 3 |
| `report check 보고서` · `report update 보고서 [--region n] [--to 기록] [--dry-run] [--force]` | 구역마다 더 새 기록·낡음·손으로 고침 · 같은 모양으로 다시 만들어 차이를 보이고 적용(손으로 고친 구역은 고친 곳을 보이고 `--force`일 때만). '더 새 기록'은 같은 계산을 새 자료로 다시 한 것만 — 바꿔 끼운 과거 재현·다른 회차에 묶은 전망·다른 식이나 표본의 후보는 고르지 않는다 | `update`가 손으로 고친 구역을 건너뛰었으면 3(`--dry-run`은 0) |

스크립트(`.eqs`) 안에서는 손으로 고친 구역을 건너뛴 단계(`note run`·`report update`·`report add --key`)가 멈추지 않고 `!`(까닭과 함께)로 남고 실행은 이어 갑니다.

## 스크립트 — run x.eqs · run --replay · check x.eqs · script

Equion 스크립트(`.eqs` — 한 줄이 equion 명령 하나, 문법은 [파일 형식 — 스크립트](formats.md#스크립트flowseqs와-실행-기록workrun))는 프로젝트 안에서
`equion run`으로 돌고, 실행 기록 `work/run/<이름>/`(`run:`)을 남깁니다(D36). 프로젝트는 스크립트에서 위로 올라가며 `equion.toml`을 찾습니다(`-p`로 줄 수 있다).

| 명령 | 하는 일 |
|---|---|
| `equion run FLOWS/monthly.eqs` | 실행 — 단계마다 한 줄(`[3/11] 줄 ✓ 결과`), 끝에 실행 기록 이름·표시·종료 코드. `-q`는 끝 줄만, `-v`는 단계의 출력까지 |
| `--set 이름=값` · `--params 파일.json` | 매개변수(목록은 띄어 쓴 값 — `--set scenarios="base oil20"`). 스크립트에 없는 이름이거나 값에 선택지(`-`로 시작하는 수 아닌 것)가 있으면 실행하지 않는다(3) |
| `--from 3` · `--from "과거 재현"` | 그 단계 번호·`##` 제목부터(앞 단계는 '건너뜀' — 그 단계의 기록이 필요한 `{hs}` 등은 프로젝트의 가장 새 기록) |
| `--dry-run` | 미리보기 — 단계마다 실행할 줄(바꿔 넣은 값, 실행 때 정해지는 값은 `{…}` 그대로)·바꾸는 파일·Python 단계·문제. 기록을 남기지 않는다 |
| `--fail-on` · `--threads` · `--log` · `--run-id 이름` · `--json` | `.py`와 같다(`--run-id`는 실행 기록 이름). `.py`만의 선택지(`--smpl`·`--watch`·`-i`·`--out`·`--format`·`--no-report`·`--plotlyjs`·`--redact`·`--` 인자)는 거절한다 |
| `equion run --replay run:monthly_0001` | 그때 그대로 다시 — 단계마다 같음(`=`)·다름(`≠`)과 까닭. 프로젝트는 바꾸지 않는다 |
| `equion check FLOWS/monthly.eqs [--set …]` | 실행 없이 검사 — 문법·명령(허용 목록)·선택지·`{이름}`·매개변수·모형·블록·시나리오·부품·노트·보고서·포함한 파일 |
| `equion script new 이름 --from-records 기록…` · `--last n` | 작업 기록의 명령으로 초안 `FLOWS/이름.eqs`(`-p`·`--as`·`--note`·`--json`은 뺀다 — 다시 돌려도 이름이 겹치지 않게) |
| `equion script export FLOWS/monthly.eqs --py [-o 파일]` | 같은 일을 하는 Python(`eqn.script.session` — 같은 명령·같은 기록) — 반복·조건을 더하려면 이것을 고친다 |
| `equion data inbox` · `data build --inbox ask·auto` | 받은 원자료(`DATA/raw/inbox/`) — 짝지을 출처와 틀 검사 미리보기 · 넣고 회차 만들기 |

`.eqs`의 종료 코드(D15 안에서): 단계가 실패하면 **그 단계의 종료 코드**(입력 오류 3 · 스크립트 오류 1 · 풀이 실패 2) · `expect --stop`에 걸리면 **2** ·
끝에 `--fail-on` 상태의 기간이 있는 HS·전망 기록이 있으면 **2** · 문제가 있는 스크립트(실행 전 검사)·모르는 `--set`은 **3**(실행하지 않음) ·
`--replay`는 다른 단계가 있으면 **2** · Ctrl+C **130**.

```python
helptext("script", "new", "--help")
helptext("script", "export", "--help")
```
<!-- out -->
```text
사용법: equion script new [-h] [--from-records 기록 [기록 ...]] [--last n] [--title TITLE] [--force] [--project 폴더]
                       [--json]
                       이름

인자:
  이름

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --from-records 기록 [기록 ...]
                        이 기록들의 명령을 차례로
  --last n              최근 기록 n개의 명령(실행 기록 run: 제외)
  --title TITLE         제목(첫 주석 줄)
  --force               이미 있으면 덮는다
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더에서 위로)
  --json                결과를 JSON으로
사용법: equion script export [-h] --py [-o 파일.py] [--force] [--project 폴더] [--json] 스크립트.eqs

인자:
  스크립트.eqs

옵션:
  -h, --help        도움말을 보이고 끝낸다
  --py              Python으로(지금은 이것만)
  -o, --out 파일.py   쓸 파일(기본: 같은 자리의 .py)
  --force           이미 있으면 덮는다
  --project, -p 폴더  프로젝트 폴더(기본: 지금 폴더에서 위로)
  --json            결과를 JSON으로
```

## 이정표·묶음 — milestone · bundle

중요한 때(전망 확정 등)의 정의 파일 사본 · 자료 회차 · 고정한 기록을 이름으로 묶어 두고(`work/milestones/<이름>/`), 지금과 견주고, 정의를 그때로
되돌립니다. 다른 PC로 옮길 때는 묶어 보내기(zip 하나). 형식은 [파일 형식 — 이정표와 묶음](formats.md#이정표workmilestones와-묶음equion-bundle).

```python
helptext("milestone", "--help")
helptext("bundle", "make", "--help")
helptext("bundle", "open", "--help")
```
<!-- out -->
```text
사용법: equion milestone [-h] 동작 ...

인자:
  동작
    list      이정표 목록
    make      이정표를 만든다(work/milestones/이름/ — 정의 파일은 바꾸지 않는다)
    show      이정표와 지금 — 바뀐 정의 파일과 차이, 자료 회차
    restore   정의를 이정표 때로 되돌린다(바뀜 기록에 남는다 — 그것도 되돌릴 수 있다)

옵션:
  -h, --help  도움말을 보이고 끝낸다
사용법: equion bundle make [-h] [--out 파일] [--raw] [--records {keep,all,none}] [--project 폴더] [--json]

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --out 파일              zip 경로(기본 exports/<프로젝트>_<날짜>.zip — 상대 경로는 프로젝트 폴더 기준)
  --raw                 원자료(DATA/raw/)도 넣는다
  --records {keep,all,none}
                        기록 — keep: 채택·고정·가리키는 것(기본) · all · none
  --project, -p 폴더      프로젝트 폴더(기본: 지금 폴더)
  --json                결과를 JSON으로
사용법: equion bundle open [-h] [--json] 묶음 폴더

인자:
  묶음          묶음 파일(.zip)
  폴더          풀 폴더(없거나 비어 있어야 한다)

옵션:
  -h, --help  도움말을 보이고 끝낸다
  --json      결과를 JSON으로
```

| 명령 | 하는 일 | 종료 코드 |
|---|---|---|
| `milestone make 이름 [--note 글]` | 이정표를 만든다 — 정의 파일은 바꾸지 않는다 | 이름이 있으면 3 |
| `milestone list` · `milestone show 이름 [--diff]` | 이정표 목록 · 그때와 지금 — 바뀐 정의 파일과 차이, 자료 회차 | 없는 이정표 3 |
| `milestone restore 이름 [--file 경로]…` | 정의를 이정표 때로 되돌린다(바뀜 기록에 남는다 — 그것도 되돌릴 수 있다). `--file`이면 그 파일만 | 없는 이정표 3 |
| `bundle make [--out 파일] [--raw] [--records keep·all·none]` | 정의 · 노트 · 보고서 · 지금 자료 회차 · 남길 기록(과 그 기록이 쓰는 회차) · 이정표를 zip 하나로. 원자료(`DATA/raw/`)는 `--raw`일 때만, 바뀜 기록은 넣지 않는다. 기본 `exports/<프로젝트>_<날짜>.zip`(상대 경로는 프로젝트 폴더 기준) | 0 |
| `bundle open 묶음.zip 폴더` | 묶음을 빈 폴더에 풀어 프로젝트로 — 폴더 밖을 가리키는 경로가 든 묶음은 거절 | 폴더가 비어 있지 않으면 3 |

흐름은 [R65](../howto/model.md#r65-이정표와-묶어-보내기--확정한-때를-남기고-다른-pc로-옮기기).

## Claude용 안내 — guide

Equion 프로젝트에서 일하는 Claude가 먼저 읽는 **모형 작업 안내**(규칙·프로젝트 지도·명령·분석·판단 기준·기록 읽기·보고 꼴)와 Claude Code **스킬
초안**이 패키지에 들어 있습니다(`equion/help/`). 안내의 명령·분석·허용 목록 표는 등록부와 명령줄에서 만들어 코드와 늘 같습니다
(`python docs/make_api.py --check`가 검사한다). 예제 프로젝트의 `CLAUDE.md`가 Claude Code에게 먼저 `equion guide`를 읽게 합니다.

| 명령 | 하는 일 |
|---|---|
| `equion guide` | 모형 작업 안내를 보인다 |
| `equion guide --path` | 안내 파일의 경로 — Claude에게 "이 파일을 읽어"라고 줄 때 |
| `equion guide skill` | 스킬 초안(`SKILL.md` — `name: equion`)을 보인다 |
| `equion guide skill --install user` · `--install project [-p 폴더]` | `~/.claude/skills/equion/SKILL.md` · `<프로젝트>/.claude/skills/equion/SKILL.md`에 쓴다(사람이 시킬 때만 — 다른 내용이 있으면 `--force` 없이는 덮지 않는다) |
| `equion guide docs` · `equion guide docs 문서` | 함께 설치된 사람용 문서 — 목록, 이름(`manual` · `follow` · `follow-01-quarterly` …)을 주면 그 문서(md). 인터넷 없이 읽는다. Lectern Studio 에서는 분석 공간의 '설명서' (0.10.1) |

```python
helptext("guide", "--help")
```
<!-- out -->
```text
사용법: equion guide [-h] [--path] [--install {user,project}] [--project 폴더] [--force]
                  [{claude,skill,docs}] [문서]

Equion 프로젝트에서 일하는 Claude가 먼저 읽는 안내(규칙·프로젝트 지도·명령·분석·판단 기준·보고 꼴)와 Claude Code 스킬 초안. 스킬은 --install로 시킬 때만 쓴다.

인자:
  {claude,skill,docs}   claude: 모형 작업 안내(기본) · skill: 스킬 초안(SKILL.md) · docs: 함께 설치된 사람용 문서(사용설명서·따라하기)
  문서                    (docs) 문서 이름 — manual · follow · follow-01-quarterly … (없으면 목록)

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --path                파일 경로만 — Claude에게 '이 파일을 읽어'
  --install {user,project}
                        (skill) 스킬 폴더에 쓴다 — user: ~/.claude/skills/equion/ · project:
                        <프로젝트>/.claude/skills/equion/
  --project, -p 폴더      (--install project) 프로젝트 폴더
  --force               (--install) 다른 내용의 스킬이 있어도 덮는다
```

## 작업 프로세스 — serve

Lectern Studio 의 분석 공간(과 Lectern 0.131~0.137 의 Equion 탭)이 띄워 두는 작업 프로세스입니다. 표준 입출력으로 JSON 한 줄씩 요청을 받아 폴더 안의 `.equion` 파일을 읽고 고칩니다.
사람이 직접 칠 일은 드뭅니다 — 주고받는 꼴과 요청 여덟 가지는 [작업 프로세스 규약](protocol.md).

```python
helptext("serve", "--help")
```
<!-- out -->
```text
사용법: equion serve [-h] [--stdio] [--who {lectern,terminal,claude}] [폴더]

표준 입출력으로 JSON 한 줄씩 요청을 받아 .equion 파일을 읽고 고치는 작업 프로세스. Lectern Studio(와 옛 Lectern 의 Equion 탭)가 띄워 둔다 — 사람이 직접
칠 일은 드물다. 규약: docs/reference/protocol.md

인자:
  폴더                    프로젝트 폴더(기본: 지금 폴더) — 경로는 모두 이 안만

옵션:
  -h, --help            도움말을 보이고 끝낸다
  --stdio               표준 입출력으로(지금은 이것만)
  --who {lectern,terminal,claude}
                        한 일 기록의 '누가'(기본 lectern)
```

## Lectern에 등록 — lectern

Lectern 0.131~0.137 의 설정 폴더에 이 equion 을 등록합니다. Lectern Studio 에는 equion 이 함께 들어 있어 등록하지 않습니다. Lectern 을 다시 켜면 사이드바에 Equion 탭이 보이고, 그 탭이 등록한 실행 파일을
작업 프로세스(`serve`)로 띄웁니다. 등록 파일은 Lectern 설정 폴더의 `addons\equion.json` 하나 — 이름·탭 이름·실행 파일의 전체 경로·판·규약 판.
등록하기 전에 실행 파일을 `--version` 으로 불러 equion 인지 봅니다. 설정 폴더는 Lectern 과 같은 규칙(`LECTERN_CONFIG_DIR` → `%APPDATA%\Lectern`).

```python
helptext("lectern", "install", "--help")
```
<!-- out -->
```text
사용법: equion lectern install [-h] [--exe 경로] [--tab 이름] [--no-check] [--if-under 폴더] [--json]

옵션:
  -h, --help     도움말을 보이고 끝낸다
  --exe 경로       등록할 equion 실행 파일(기본: 지금 도는 equion의 것)
  --tab 이름       탭 이름(기본 Equion, 20자까지)
  --no-check     실행 파일을 --version 으로 확인하지 않는다
  --if-under 폴더  이미 있는 등록이 이 폴더 안의 실행 파일의 것일 때만 판을 맞춘다 — 없으면 새로 등록하지 않는다(설치 파일이 쓴다)
  --json         결과를 JSON으로
```

| 할 일 | 하는 일 | 종료 코드 |
|---|---|---|
| `install` | 등록(있으면 바꾼다) — `--exe` 로 다른 실행 파일, `--tab` 으로 탭 이름 | 0 · 실행 파일이 없거나 equion 이 아니면 3 |
| `status` | 등록되어 있는지, 등록한 판·규약 판이 이 equion 과 맞는지 | 0 |
| `uninstall` | 등록 파일만 지운다 (`.equion` 파일은 그대로, 없으면 '없습니다'). `--if-under 폴더`면 등록한 실행 파일이 그 폴더 안의 것일 때만(설치 파일의 제거가 쓴다) | 0 |

## 환경변수

| 이름 | 뜻 |
|---|---|
| `EQUION_PARAMS` | 스크립트 매개변수 JSON(`--set`이 그 위에 덮는다). 옛 이름 `MACROMODEL_PARAMS`도 읽는다 |
| `EQUION_THREADS` | `--threads`가 다시 실행할 때 쓴다(직접 둘 필요 없음) |
| `LECTERN_CONFIG_DIR` | `equion lectern` 이 쓰고 읽는 Lectern 설정 폴더(Lectern 의 시험용 변수와 같다) — 없으면 `%APPDATA%\Lectern` |
| `EQUION_WHO` | 작업 기록·바뀜 기록의 '누가'(`lectern`·`script` …) — 없으면 Claude Code 안(`CLAUDECODE`)은 `claude`, 명령줄은 `terminal`. 스크립트의 단계는 `script` |
| `EQUION_RUN` | 스크립트 실행 안에서 만든 기록·바뀜 기록에 그 실행 이름(`run:…`)을 적는다(스크립트가 정한다) |
| `EQUION_NO_ASK` | `1`이면 묻지 않는다(`data build --inbox ask`가 `auto`처럼 — 재연이 쓴다). `CI`가 있어도 묻지 않는다 |
| `EQUION_NO_PYTHON` | 있으면 Python을 돌리지 않는다 — 스크립트의 `py` 단계와 노트의 Python 블록을 건너뛰고 터미널에서 돌리라고 알린다(Lectern의 작업 프로세스가 쓴다 — D62·D70) |
| `EQUION_ALLOW_PICKLE` | `1`이면 레거시 pickle 파일을 연다(열 때 코드가 실행될 수 있다 — 믿을 수 있는 파일만). 함수의 `allow_pickle=True`·`equion convert … --allow-pickle`과 같다 |
| `PYTHONIOENCODING` | 화면 출력 인코딩. 정하지 않았으면 Windows에서 콘솔이 아닌 곳(파이프·파일)으로 나가는 출력은 UTF-8, 콘솔은 그대로. 정한 인코딩에 없는 글자(영문 Windows의 cp1252 등)는 멈추지 않고 `\uXXXX`로 바꿔 쓴다 |

관련: [파일 형식 — 보고서 폴더·manifest](formats.md) · [명령줄 레시피](../howto/cli.md)
