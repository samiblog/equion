# CLAUDE.md

이 파일은 Claude Code가 `equion` 저장소(패키지 **Equion**)에서 작업할 때 참고하는 가이드입니다.

## 프로젝트 개요

**Equion** — 개별 방정식과 비선형 연립방정식의 추정·풀이·시뮬레이션 패키지(`equion/`). 방정식 텍스트를
**파서 → IR**로 바꿔 추정하고, **블록 분해 + 해석적 자코비안 Newton**으로 연립 풀이·Historical
Simulation(HS)·전망·시나리오를 수행한다. **방정식(회귀 체계)은 언제든 바뀌는 입력**이고 엔진이 그것을
견고하게 받아야 한다. 패키지는 특정 모델에 묶이지 않는다.

- **저장소 분리(D30, 2026-11-08)**: 이 저장소는 `macro_model`에서 패키지만 떼어 **새 기록**으로 시작했다. 한국 거시모델
  (자료·방정식·HS 기준선·드라이버·한국 모델 시험·`IMPROVEMENTS.md`)은 비공개 저장소 `macro_model`에 남고, 그쪽이 `equion`을
  판 번호로 가져다 쓴다. **이 저장소에는 실제 자료를 넣지 않는다** — 시험·문서·예제는 예제 자료 `eqn.datasets`만 쓴다
  (예제 '가상 나라' `macro_q·macro_m·macro_a`는 미국 공공 영역 통계를 바꾼 가상 자료 — D71, 받은 원자료는 넣지 않는다).
- **이름(D16)**: 패키지·import·명령 `equion`(별칭 `import equion as eqn`), 파일 `.equion`(D69). 데스크톱 앱 Equion Desk는
  그만뒀다(D68 — 코드는 태그 `desk-v0.2.0rc3`). 0.5.0에서 `macromodel` → `equion`으로 바꿨다 —
  옛 `.mmw` 워크파일·`macromodel-run` 보고서·레거시 pickle(`macromodel.*` 경로)·`MACROMODEL_PARAMS`는 계속 읽는다.
- Equion **0.15.0** (2027-01-01, 공개 버전 하나 — 엔진 형식 표시 `ENGINE_VERSION`은 내부 값). 결정 D1~D81(`docs/DECISIONS.md`),
  진행 `docs/ROADMAP.md`, 바뀐 점 `CHANGELOG.md`. 사용자 문서 첫 페이지 `docs/README.md`(D27), 문서 검사 `docs/build_docs.py`.
- **방향(D68, 2026-12-20 — 제안서 `docs/LECTERN.md`)**: 인터페이스는 둘 — ① **명령줄**: 사람도 쓰지만 주로 AI(Claude Code)가 안내
  문서(`equion guide`·스킬)를 받고 사람과 대화하며 친다 ② **Lectern Studio 의 분석 공간**(0.138부터 — equion 을 함께 담은 Lectern. 그 앞 0.131~0.137은 사이드바의 'Equion' 탭, D70 —
  Lectern은 등록된 equion을 작업 프로세스 `equion serve --stdio`로 띄워 JSON 한 줄씩 주고받고, 돌려받은 md를 그린다). 라이브러리(워크파일 API)는
  그 아래 층. 작업 단위는 **`.equion` 파일 하나**(D69 — JSON, EViews 워크파일처럼 자료·식·모형·결과·한 일을 한 파일에). 프로젝트 폴더
  (`equion.toml`, D32~D38)는 큰 모형의 정기 운영 층으로 남기고 새 기능은 넣지 않는다. 단계 F0~F6은 `docs/ROADMAP.md` '새 방향'.
  독립 데스크톱 앱(Equion Desk)은 그만뒀다 — 기획 자료는 `docs/archive/`.

## 실행 환경

**`uv` 자체 가상환경(`.venv`)**. 의존성은 `pyproject.toml`에 **범위**(numpy>=2.1·pandas>=2.2.2·scipy>=1.14·openpyxl·tomlkit,
Python>=3.12 — 회귀 패키지 없음, D17·D19), 이 저장소 환경은 **`uv.lock`이 정확한 버전·해시로 고정**(numpy 2.4.4·pandas 3.0.2·
scipy 1.17.1). pyarrow·plotly는 선택 기능(`equion[parquet]`·`[plot]`, dev 그룹엔 포함). Python은 `.python-version`(3.13).
문서의 출력은 `uv.lock` 판으로 만든 것이다.

> BLAS·CPU 차이(OpenBLAS 커널, MKL)로 말자리 수치가 달라질 수 있다. 결과 비교는 **md5가 아니라 허용오차**로 한다.

```bash
uv sync                 # 노트북 커널 포함 + equion 편집 가능 설치(명령 .venv/bin/equion). 코어만: --no-dev

uv run equion new demo                        # 바로 도는 예시 프로젝트(자료·방정식·스크립트)
uv run equion new prj --template project      # 블록·모형 조립 프로젝트(equion.toml·자료 정의·첫 회차) → cd prj; equion assemble main · model define 이름 --blocks a,b · block define 이름
uv run equion data list -p prj               # 자료 회차 — add 파일 [--source 출처] · build [--use] · use 회차 · diff · impact · preview 파일 · define 출처 --series 이름=열
uv run equion est demand:CN -p prj --sim      # 작업 명령(기록 work/) — est · adopt · compare · hs [--swap·--vs·--replay] · sim · propose · export · work · history
uv run equion view list -p prj                # 보기(VIEWS/*.toml) — view define 이름 --series Y,CN --show yoy (어느 시리즈를 어떤 모양으로 볼지)
uv run equion an list -p prj                  # 분석(등록부) — an <분석> <대상> · an keep · note run·check · report new·add·check·update
uv run equion run prj/FLOWS/monthly.eqs       # 스크립트(.eqs) — --dry-run · --set · --from · run --replay run:… · check x.eqs · script new·export --py · data inbox
uv run equion check demo/EQUATIONS/model.txt --data demo/DATA/data.csv   # 실행 없이 검사
uv run python docs/make_api.py                # docs/reference/api.md·Claude용 안내의 표 다시 만들기(공개 docstring·명령·분석을 고쳤을 때, --check)
uv run equion guide                           # Claude용 모형 작업 안내(equion/help/guide.md) · guide skill [--install user|project]
uv run python installer/build.py              # Windows 설치 파일(installer/dist/equion-<판>-setup.exe — Inno Setup 6) · installer/smoke.py 로 시험
uv run python docs/build_docs.py              # 문서 예제 실행 → 출력 채우기 · examples/ 내보내기 (--check: 바꾸지 않고 검사, --only 경로)

uv run python tests/test_engine.py            # 엔진 회귀 131/131 (일관성·DSL·보안·구조·HS·시나리오·기간 모듈·입력 한도/퍼징·안정성·기여도 분해·희소·stacked MCE·풀리지 않은 까닭 O…)
uv run python tests/test_workfile.py          # 워크파일 API 138/138 (함께 추정한 것을 모형의 부품으로 G(D81)·다시 계산·이름 바꾸기·견주기 F(D79)·로그·.equion·npz 저장·선택 의존성·메타데이터·페이지·주기 변환·Denton/Chow-Lin·STL 포함)
uv run python tests/test_cli.py               # 명령줄 93/93 (보안·Windows 인코딩·명령 한 줄 실행기 포함)
uv run python tests/test_eqfile.py            # .equion 파일 72/72 (함께 추정한 것과 형식 판 4 K(D81)·왕복 비트 일치·한 모양·숫자·지문과 낡음·함께 쓰기·형식 검사·옛 형식·check·크기·그룹과 형식 판 2·그래프의 모양과 형식 판 3)
uv run python tests/test_scenarios.py         # 상황별 시나리오 93/93 (합성 자료 — 경계·오용·연/월·명령줄·예제 자료·기간 표기·플랫폼 무관)
uv run python tests/test_stats.py             # 자체 통계 191/191 (OLS·WLS·GMM·LIML·PDL·AR 오차·ECM·예측 평가·시스템(SUR·3SLS·FIML)·비선형(NL-2SLS·비선형 시스템·FIML)·VAR·VECM·강건 공분산·진단·단위근·기초 통계)
uv run python tests/test_ast_formula.py       # 66/66 (레거시 formula 유틸)
uv run python tests/test_100_equations.py     # 100/100
uv run python tests/test_error_equations.py   # 에러 검증 시각화
uv run python tests/test_journeys.py          # 사용자 관점 시나리오 65/65 (docs/TEST_SCENARIOS.md — 한 해 운영·협업·실패와 회복·적대적 입력·이식성·명령줄·규모·2차판 J8·여러 달 운영·끊김과 동시 실행·낯선 받은 파일·풀리지 않는 모형 J9~J12)
uv run python tests/test_guide.py             # Claude용 안내·스킬 37/37 (자동 표가 코드와 같음·예시 명령이 모두 읽힘·방정식 예·guide 명령·예제 CLAUDE.md·파일로 일하기·함께 설치하는 문서와 묶음·짧은 스킬과 표시)
uv run python tests/test_filecmds.py          # 파일 명령 159/159 (VAR·VECM·오차수정모형·속성 T(D81)·등록·새 파일(이름 없이도)·보기·고치기·다시 돌리기·오류·분석·차트 색·함께 쓰기·대화 장면·snapshot·0.12.0의 새 동작 L·값 고치기 M·차트 N·자료 줄 O·되돌리기 P·풀리지 않은 까닭 Q·`--out` R·다시 계산과 이름 바꾸기와 견주기 S)
uv run python tests/test_serve.py            # 작업 프로세스 규약·Lectern 등록 259/259 (종류의 이름·VAR의 할 일·속성 폼 E(D81)·뜨기·목록·개요·폼·설명서·고치기·거절(폴더 밖·숨김·모르는 요청)·함께 쓰기(conflict)·견고함·탭과 터미널의 하루·판 2 화면 자료 V·객체 중심 W·명령 줄의 제안·설명서·기록 X·값 격자와 지문 Y·차트 고치기 Z·되돌리기 N·진행과 멈춤 P·앞글의 짝 F)
uv run python tests/test_file_journeys.py     # 파일 시나리오 65/65 (FJ1~FJ17 — 가상 나라 자료: 주기 실수·계절성·위기·넘겨받기·git 차이·손으로 고친 파일·엇갈린 저장·장기 전망·AI의 실수·규모·한글 경로·읽기 전용·낡음·객체를 골라 일하기·다른 프로그램 습관으로 친 줄·분기마다 손으로 적는 값)
uv run python tests/test_script.py            # 스크립트·재연 87/87 (문법·값 바꿔 넣기·허용 목록·받은 원자료·실행 기록·expect·Python 단계·미리보기·검사·재연·초안·Python으로·명령줄·완료 기준)
uv run python tests/test_analysis.py          # 분석·노트·보고서 139/139 (등록부·보는 분석 = 엔진·남기기(정의·후보)·노트(블록 더하기)·보고서·명령줄·분석 시나리오 A1~A5·기초 통계 분석·요인 나누기)
uv run python tests/test_work.py              # 작업 명령·기록 228/228 (저장소·바뀜 기록·md·est·기준·adopt·compare·HS 기록·replay·sim·est --adopted·propose·export·명령줄·장면 2·4·5)
uv run python tests/test_project.py           # 프로젝트 282/282 (equion.toml·부품·조립 검사·블록 HS·항등식 검사·자료 정의·회차·상대 기간·assemble/ident/data 명령·원자료 미리보기·정의 쓰기·모형과 블록 정의·보기·묶음과 식 한 줄·시나리오 쓰기·시점이 열로 가는 표·이정표·묶어 보내기)
uv run python tests/test_docs.py              # 문서 검사(build_docs --check: 예제·출력·링크·API 설명과 예제·doctest)

uv run pytest                                 # 위 묶음을 한 번에(파일마다 test_suite())

# 의존성 추가/제거: uv add <pkg> / uv remove <pkg>  (pyproject.toml·uv.lock 자동 갱신)
# CI(.github/workflows/ci.yml): locked(3 OS × py3.12~3.14)·minimal(선택 의존성 없이)·lowest·latest·audit — 2026-11-12부터 꺼 둠(사용자 지시, 로컬 시험으로 확인)
```

> ⚠ uv는 **0.13.7 이상**(`pyproject.toml`의 `[tool.uv] required-version` — CI의 setup-uv도 이 값을 따른다).
> 옛 uv(0.5.x)는 pyproject를 고치면 lock의 무관한 마커까지 다시 썼고, 저장소 최상위에서 `uv run equion`이 실패했다.
> `pyproject.toml`의 의존성·버전을 고치면 다음 `uv run`이 lock을 갱신하므로 `git diff uv.lock`으로 바뀐 줄을 확인한다.
> 줄바꿈은 `.gitattributes`가 LF로 고정한다(Windows의 `core.autocrlf`와 무관 — 문서 도구·`equion new`도 LF로 쓴다).
> 패키지는 설치형(hatchling, `[project.scripts] equion`)이라 `uv sync`가 편집 가능 설치한다(D6).

## 파일 구조

### `equion/` 패키지

| 모듈 | 역할 |
|------|------|
| `formula/parser.py` | **DSL 파서**: 줄 분류(최상위 `=`·`c(n)`), 괄호 깊이 기준 항 분리, EViews 표기(`X(-1)`·`^`·`@pc`…·시차범위), 꼬리 지시자(`@smpl`·`@inst`·`@coef`·`@start`), **허용 목록 검증(보안)** |
| `formula/ir.py` | **IR**: 시계열 연산 → `Var(이름,시차)` 산술식 전개, 벡터 평가(추정), 코드 생성(풀이), 기호 미분(자코비안), 표시 문자열 |
| `formula/ast_formula.py` | (레거시) user→pandas 문자열 변환·정규화·대소문자 교정·매크로. 입력은 허용 목록 검증. 풀이 경로는 쓰지 않음 |
| `data/dataset.py` · `io.py` | `Data`(주기 인지 `@seas`/`@d`/`@step`/`@trend`, 지시자 레지스트리, `extend`·`fill_series`) · 파일 읽기 |
| `data/source.py` | **불러오기 틀(D34)**: 원자료(csv·xlsx)를 틀(시트·열 이름 줄·단위 줄·시점 열·결측 표시·천 단위)대로 읽기 — 흔한 시점 꼴(`2003년 4/4분기`·`2003.10`…), 칸 위치(`D7`)와 함께 결측·숫자 아닌 칸, cp949 csv, 파일 해시, 시점이 열로 가는 표(`time_axis`·`time_row`·`name_col` — D60)와 여러 줄 머리(`header_row = [3, 4]`) |
| `data/transform.py` | 주기 변환(집계·확장)·Denton·Chow-Lin·STL·고전 분해(D26) — 시간 인덱스 연산은 periods를 거친다 |
| `data/periods.py` | **기간·주기 연산은 모두 여기**(주기 추론·Period 변환·기간 첫날 인덱스·리샘플·개월 이동·`locate`) — 다른 모듈은 pandas 시간 API를 직접 부르지 않는다(pandas 버전 변화 흡수). 인덱스에 pandas freq를 달지 않는다(분기 라벨 `.loc["2001Q2"]`가 회계 분기로 어긋남). 다른 주기의 시점 표기(연간에 `2000Q1`)는 오류. `worktable/freq.py`는 옛 이름 재노출 |
| `estimation/equation.py` | `Equation` — OLS·TSLS·NLS(해석적 자코비안 — c(n) 식에 `@inst`면 NL-2SLS, D64)·fixed(결과는 `equion.stats`), 계수 공분산 `cov`·`lags`, 중심화 R², 시스템 인터페이스(`target`·`system_rhs`·`coef_vector`), 번들 직렬화 |
| `stats/` | **자체 통계(D17·D20~22)**: `regression.py`(OLS 유사역행렬 — 0.5.0까지의 외부 패키지와 같은 계산 순서, TSLS·NLS·fixed 결과 `Results`) · `robust.py`(HC0~3·HAC) · `diagnostics.py`(LM·Ljung-Box·White·BP·ARCH·JB·RESET·Wald·Chow·CUSUM·재귀) · `unitroot.py`(ADF·KPSS·Engle-Granger·Johansen) · `describe.py`(기술 통계·상관·ACF·PACF·교차상관·히스토그램·쌍별 그랜저 — D50) · `_tables.py`(MacKinnon·MHM 수치표, 고지 `THIRD-PARTY-NOTICES.md`) · `forecast.py`(예측 평가·Diebold-Mariano) · `system.py`(SUR·2SLS·3SLS·FIML, 계수에 비선형인 시스템 `fit_nonlinear`·`fit_fiml_nonlinear` — D64) · `var.py`(VAR·VECM) · `result.py`(`TestResult`) |
| `system/analyzer.py` | `SystemEquation`·`ModelSystem`: 정규화 매칭(Kuhn)·정방성/중복/미지 변수 검사·블록 분해(Tarjan)·구조 캐시 |
| `system/compiler.py` | 블록 잔차·자코비안 파이썬 함수 생성(색인 참조, builtins 없음) |
| `system/solver.py` | Newton(스케일링·라인서치, 큰 블록은 희소 LU) / Gauss-Seidel / Broyden / hybr / lm + 폴백 |
| `system/simulate.py` | 기간 루프: dynamic·static·fit, `on_missing`·`on_fail` 정책, 기간 상태, control, MCE(Fair-Taylor·stacked) |
| `system/model.py` | `Model` — `simulate`·`hs`·`solve`·블록 보기·`input_gaps`·시나리오 위임. 결과저장은 reporting |
| `system/diagnose.py` | **풀리지 않은 까닭(D78)** — `explain(sim)`: 실패한 기간의 값(`SimulationResult.trace`)으로 되먹임(식마다의 몫)·둘레에서 맞는 값 찾기·겹친 식·정의역·빈 값. 풀이 셈은 건드리지 않고 물을 때만 — `SolveResult.why()`, 파일 동작의 '풀리지 않은 까닭' 절·`solved`의 `why` |
| `system/analysis.py` | 동태 안정성(선형화 동반행렬 고윳값)·시나리오 기여도 분해(Shapley) |
| `scenario/scenario.py` | `Scenario`(override·exclude·add-factor·충격·control)·전망 보조·확률적 모의·control·승수 |
| `reporting/results.py` · `charts.py` · `markdown.py` · `sources.py` | 결과 CSV(상태 열 포함) / 표시·차트 / md 렌더러(기록 카드·출력 객체 `.md()` — 파이프 표·vega-lite 선·막대·색 격자·산점도) · `sources.py`: 보고서에 옮길 표·차트의 자료 줄(`--cite` — Studio 의 규칙과 글자까지 같다, D77) |
| `workfile/` | **워크파일 API(라이브러리 1단계)**: `workfile.py`(`Workfile`·`wfopen`·`wfcreate`·smpl·genr·read/write·저장(`.equion`, `.eqw`로 끝나면 옛 폴더)·`ecm`·`forecast_eval`·`meta`·`page`·`convert`·`seas`) · `eqfile.py`(**`.equion` 파일(D69)** — 형식 판 1~4(판 2 = 그룹이 든 파일 — D76, 판 3 = 모양을 정한 그래프가 든 파일 — D77, 판 4 = 추정한 시스템·VAR·VECM이나 거기서 나온 식이 든 파일 — D81, `needed_version`) · 한 모양 쓰기 `dumps`·읽기 `loads`·문서 ↔ 워크파일·결과의 지문과 낡음 `stale`·형식 검사 `check_file`·자물쇠와 `revision`으로 함께 쓰기 `write`, 모양 정의 `equion.schema.json`) · `objects.py`(방정식·모델·시나리오·그룹(`GroupObject` — D76)·그래프·표·메모 객체, `SolveResult`, `ECMResult`) · `sysobj.py`(시스템 객체 — 계수에 비선형인 식도, D64) · `varobj.py`(VAR·VECM 객체) · `output.py`(출력 객체·스풀·`eqn.show`·`eqn.verbose`) · `runtime.py`(`eqn.params`) · `actions.py`(**파일 동작(D68 F2)** — 등록 `FileAction`·`run_action`(자물쇠 안에서 읽기 → 고치기 → 한 일 → 쓰기)·`view_action`(메모리에서 보기만)·`catalog`·`new_file`·`snapshot`, 등록부 분석을 파일에 `_FileProject`, 0.12.0의 `group`·`seas`·`disagg`·`wald`·`omitted`·`redundant`·`eqview`·`system`·`fcsteval`·`verbs`, 시나리오의 경로 `--override`·`--addfactor`·`--control`, 0.13.0의 `edit`·`solution`·`undo`·`redo`, 0.14.0의 `refresh`·`rename`·`compare`, 0.15.0의 넓힌 `meta`) · `kinds.py`(**객체 종류의 이름과 뜻(D81)** — 목록의 묶음과 창 머리는 여기서만) · `joint.py`(**함께 추정한 것(시스템·VAR·VECM)과 거기서 나온 식(D81)** — 표본·지문 `fingerprint`, 나온 식의 `origin`과 계수 옮기기 `sync`, 두 단계 오차수정모형의 단기식 `ecm_spec`, 옛 파일 잇기 `link`) · `jointacts.py`(파일 동작 `var`·`vecm`·`ecm`·`varview`, 분석의 `--keep`을 객체로) · `props.py`(시리즈의 속성과 사실 — 만든 식·쓰는 곳) · `cells.py`(**값 격자와 지문(D77)** — 값 읽기 `read_values`·칸 여럿 고치기 `edit_cells`·객체의 지문 `digests`(같으면 보기도 같다)·값의 지문 `values_digest`) · `look.py`(**그래프의 모양(D77)** — 정한 것만 갖는 `look`, 자동까지 푼 한 벌 `resolve`(`Plot`), 그것을 옮겨 적는 `vega`·`plotly`) · `undo.py`(**되돌리기(D77)** — 고치기 앞의 글을 이 PC의 사용자 폴더에: `record`(run_action이 쓴 뒤)·`move`(undo·redo)·`state`(화면이 읽는 것), 한도 50번·30일·200MB. 시험은 `EQUION_UNDO=0`이나 `EQUION_UNDO_DIR`로 — 사용자 폴더에 남기지 않는다). · `refresh.py`(**낡은 결과 다시 계산(D79)** — 처음의 설정으로 식 → 풀이, 못 한 것은 `failed`, genr 시리즈는 한 일에서 찾아 알리기만) · `rename.py`(**이름 바꾸기** — 저장하는 글에서 이름이 드는 칸만 바꿔 되살린다. **객체에 이름이 드는 새 칸을 더하면 `_object`에도** — `origin`은 `_origin`) · `compare.py`(**두 파일 견주기** — 이름으로 짝, 상대 차이 1e-9). 엔진 API 위의 얇은 층 |
| `projects/` | **프로젝트 — 부품·조립 층(D32, 0.8 E1)**: `config.py`(`equion.toml` 읽기·검사 — 문제를 모아 `ProjectError`, 모형·블록 정의를 고친 새 내용 `model_text`·`block_text`) · `parts.py`(블록 파일 → 부품 `블록:목표`, 추정 없이 목표·변수) · `assembly.py`(조립 — include·exclude, 겹친 목표·모르는 변수·외생 자료 끝·블록 사이 연결·풀이 블록 → `AssemblyReport`) · `identity.py`(항등식 실측 검사) · `project.py`(`Project` — `assemble`·`model`·`hs`(블록 HS)·`ident`·`used_by`·바꿔 끼우기·`model_define`·`block_define`·`group_define`·`group_remove`·`part_add`·`part_remove`·`views`·`view_define`, `eqn.project`) · `vintage.py`(**자료 정의·회차(D34, E2)** — `series.toml`·`derived.txt` 검사, 회차 만들기 `work/data/<회차>/`(series·flags·meta·build·summary, 내용 해시로 같은 회차), 목록·차이·원자료 넣기, 원자료 미리보기 `preview_source`·정의 쓰기 `define_text`, tomlkit으로 주석 지키며 고치기) · `records.py`(**작업 명령(E3)** — `est`(판단 기준 `[criteria]`)·`adopt`(채택표 `EQUATIONS/adopted.toml` — 모형은 채택 계수로)·`compare`·`hs` 기록(조립 명세 `assembly.json`·`--swap`·`--vs`·`--replay`)·`reestimate`(`est --adopted --adopt if_pass`)) · `sim.py`(전망 기록 — 가정 `ASSUMPTIONS/`·보정항 `ADDFACTORS/`·시나리오 `SCENARIOS/`, `[forecast]`) · `scenarios.py`(시나리오 쓰기 — `scenario define·remove`, 충격 글 `POIL=+20%@start:end`, D55) · `inbox.py`(받은 원자료 `DATA/raw/inbox/` — 출처 짝짓기·틀 검사·넣기) · `analyses.py`(**분석(E4)** — 등록부의 분석 23개 구현(기초 통계 D50)·`an keep`(정의·식 후보)) · `split.py`(요인 나누기 `an split` — 두 전망 기록을 자료 → 가정 → 식으로 다시 풀어 나눔, D59) · `milestones.py`(이정표 `work/milestones/` — 정의 사본·회차·고정한 기록, 지금과·되돌리기, D61) · `bundle.py`(묶어 보내기·묶음 열기 — zip 하나, `bundle.json`, 폴더 밖 경로 거절, D61) · `partedit.py`(블록 파일의 식 한 줄 더하기·빼기 — `block add·remove`, D51) · `notes.py`(노트 `notes/*.md` — ```` ```equion ```` 블록·결과 구역·낡음·손으로 고친 구역·블록 더하기 `note add`) · `reports.py`(보고서 `reports/*.md` — 결과만 보내기·검사·새 기록으로 바꾸기) · `proposals.py`(제안 `work/proposals/` — 낡음·적용·버림) · `export.py`(`export --xlsx`) · `views.py`(보기 `VIEWS/*.toml` — 어느 시리즈를 어떤 모양으로 볼지: `load_views`·`view_text`, 계산의 입력이 아니다) · `template.py`(`equion new --template project` — 옛 이름 `desk`도 받는다, 원자료 toy_q·toy_m과 자료 정의). `Project.data_build·data_use·data_list·data_diff·data_impact·data_add·data_preview·data_define`·`span`(상대 기간 `last-N`·`next:N`). 워크파일 API 위의 얇은 층 — 추정·풀이는 엔진. `eqn.project`는 함수라 하위 패키지 이름은 `projects` |
| `work/` | **작업 기록(D33)**: `store.py`(`WorkStore` — `work/<종류>/<이름>/`·`log.jsonl`·고정·메모, 쓰기는 임시 폴더 → 옮기기) · `history.py`(바뀜 기록 `work/history/` — 전후·차이·'바깥' 고침·되돌리기) |
| `script/` | **Equion 스크립트(D36, E5)**: `language.py`(`.eqs` 문법 — 주석·`##`·`param`·`{이름}`·`expect`·`run` 포함·`py`, 허용 목록 검사) · `session.py`(`Session` — 단계를 같은 프로세스에서 명령줄 그대로, 단계 기록·`expect` 지표·`--fail-on`, 내보낸 Python도 이것) · `record.py`(실행 기록 `work/run/<이름>/` — `script.eqs`·`src/`·`defs/`·`steps/`·카드) · `runner.py`(실행·미리보기·검사·재연 — 프로젝트 사본에서 다시 돌려 숫자 비교) · `export.py`(작업 기록 → 초안, `.eqs` → Python). `eqn.script` |
| `help/` | **Claude용 안내(E6)**: `guide.md`(모형 작업 안내 — `claude.md`라 하지 않는다: 대소문자를 가리지 않는 OS에서 CLAUDE.md로 읽힌다) · `skill/SKILL.md`(짧은 스킬 — 판마다 바뀌는 문법·명령은 싣지 않고 `equion guide`를 읽게, 표시 `<!-- equion:skill 해시 -->`로 equion이 쓴 것을 알아 `--force` 없이 새 판으로 — D75) · `__init__.py`(`guide_text`·`skill_text`·`install_skill`·`skill_dir`·`skill_by_equion`, `<!-- equion:auto … -->` 표를 명령줄·등록부에서 — `make_api.py`가 맞춘다 · 함께 설치하는 사람용 문서 `docs`·`doc_text`, 묶음 `GROUPS`(chapter Lectern 에서 · guide 따라하기 · manual 사용설명서) — 원본 `docs/lectern`·`docs/follow`·`docs/manual`을 휠의 force-include가 `help/docs/`로, D73·D75). `equion guide [docs]`, `eqn.help` |
| `registry.py` | **등록부(D37)** — 분석(이름·대상 종류·받는 수 `count`·옵션·결과·만드는 것)과 노트·스크립트가 부를 수 있는 명령의 허용 목록. 명령줄 옵션·도움말이 여기서 나온다(`eqn.registry`) |
| `cli/` | **명령줄(2단계)**: `commands.py`(argparse·`run`/`check`/`info`/`new`/`assemble`/`ident`/`data`/`model`/`milestone`/`bundle`/`block`(`define`·`add`·`remove`)/`group`·`--threads` 재실행·`--watch`) · `runner.py`(스크립트 실행기·로그·종료 코드·`--fail-on`) · `report.py`(보고서 폴더·`manifest.json`·`report.html`) · `workcmds.py`(`est`·`adopt`·`compare`·`hs`·`sim`·`propose`·`export`·`work`·`history`) · `ancmds.py`(`an`·`note`·`report` — 등록부에서 옵션) · `scriptcmds.py`(`run x.eqs`·`--replay`·`check x.eqs`·`script new·export`) · `filecmds.py`(**파일 명령** `equion 파일.equion 동작`·`new 파일.equion` — 동작 등록에서 선택지, D68 F2) · `serve.py`(**작업 프로세스** `equion serve --stdio 폴더` — 규약 판 1~3, 요청 스무 가지(0.10.1의 `docs`, 0.11.0의 `screen`·`form`, 0.12.0의 `objects`·`verbs`·`line`·`complete`·`history`·화면 `object`, 0.13.0의 `values`·`undo`·`redo`·`cancel` — 늘어난 요청은 hello의 `ops`로, 읽기만 하는 요청은 파일을 바뀐 때·크기로 기억), 폴더 안 경로만, D70 F3 — `docs/reference/protocol.md`) · `objects.py`(**객체 중심(D76)** — 할 수 있는 일 표 `VERBS`(고른 것의 종류·수 → 보기·할 일, 할 일마다 파일 동작 하나와 폼의 처음 값 — 새 할 일은 여기 한 줄), `verbs_for`·`verbs_result`(파일 동작 `verbs`), 사이드바 객체 목록 `object_list`, 객체 화면 `object_screen`) · `quick.py`(**빠른 실행 줄(D76)** — 친 한 줄 → 파일 동작: 파일 명령 문법 그대로 + 줄이기 셋(`이름 = 식`·`ls 이름 식`·따옴표 없는 마지막 식), 다른 프로그램의 명령 문법은 받지 않는다(D13), `help_md` · 명령 줄의 제안 `complete`(지금 치는 낱말에 맞는 동작·이름·함수·선택지·고를 값·기간·파일, 흐린 글자 — 앞서 친 줄 먼저, 지금 동작의 꼴과 지금 칠 칸 — 무엇을 제안할지는 여기서, 화면은 그리기만) · 동작 하나의 설명서 `topic_md`(`? est`) · 한 일로 된 기록 `history`) · `ui.py`(**화면 자료(D74)** — 화면 낱말 `VOCAB`·`BASE`·대체 낱말, 시작 화면 `start_screen`, 폼 `file_form`·새 파일 `new_form`·`run_new`, 폼의 값 → 인자 `request`, 이름 저절로 `suggest_name`, 요청 글 `PROMPTS` — **equion의 새 기능·흐름은 이 낱말 안에서 만든다**: Lectern은 낱말을 늘릴 때만 고친다) · `lectern.py`(**Lectern에 등록** `equion lectern install·status·uninstall` — Lectern 설정 폴더의 `addons\equion.json`에 실행 파일의 전체 경로·판·규약 판·스킬 폴더(`skill` — Lectern 설정 'AI 도구'의 Equion 스킬, D75), D70 F5) · `propform.py`(**시리즈의 속성 폼(D81)** — 지금 값을 채우고 고친 칸만 `meta`로) · `chartform.py`(**차트 고치기 폼(D77)** — 시리즈마다의 칸·미리보기·폼을 연 뒤 바뀌었는지 `h:base`) · `errors.py`(오류 알리기 — `--json`이면 `{"error": …}` JSON 하나) · `line.py`(명령 한 줄 실행기 `run_line`·명령 목록 `catalog` — D52, Lectern 작업 프로세스(D70)가 쓴다) · `check.py` · `info.py` · `new.py`. `python -m equion` = `equion/__main__.py`. 실행 기록은 `workfile/runtime.py`의 `RunRecord` |
| `worktable/worktable.py` | (엔진 수준) `WorkTable`/`Workspace` 세션: 주기·표본, `hs(start='auto')`, `forecast`·`extend`·`simulate`·`blocks`, 번들 v3 저장/복원(v2 읽기) |
| `worktable/freq.py` · `_serial.py` | 주기 유틸·방정식 파일 파서(분류는 parser) / 번들 JSON 헬퍼 |
| `datasets/` | **예제 자료(D27)**: `toy_q`·`toy_a`·`toy_m`·`klein_like`(참 모형을 아는 가상 자료, 만드는 코드 `_make.py`·고정 시드) · 가상 나라 `macro_q`·`macro_m`·`macro_a`(공개 통계를 조금씩 바꾼 분기·월·연 — D71, `_make_macro.py`) · `load`·`describe`·`path`·`klein(path)`(사용자가 구한 실제 Klein 자료). 문서·docstring·시험 예제는 이것만 쓴다 |
| `progress.py` | **진행과 멈춤(D77)** — 되풀이마다 `step`·`check`·`task`(바깥 되풀이), 듣는 쪽은 `listen`. 멈춤 `Cancelled`는 BaseException(폴백이 삼키지 않게). 새로 오래 걸리는 되풀이를 만들면 여기를 부른다 |
| `version.py` · `_compat.py` | 엔진 버전(`project_version()`=패키지 버전) · 이름 변경 전 레거시 pickle 읽기(`macromodel.*` → `equion.*`) |

### 루트 디렉토리 레이아웃

| 위치 | 내용 |
|------|------|
| `tests/` | `test_engine.py` · `test_workfile.py` · `test_eqfile.py`(.equion 파일) · `test_filecmds.py`(파일 명령) · `test_serve.py`(작업 프로세스 규약) · `test_cli.py` · `test_stats.py` · `test_scenarios.py`(상황별 시나리오) · `test_project.py`(프로젝트) · `test_work.py`(작업 명령·기록) · `test_analysis.py`(분석·노트·보고서) · `test_script.py`(스크립트·재연) · `test_guide.py`(Claude용 안내) · `test_journeys.py`(사용자 관점 시나리오 — `docs/TEST_SCENARIOS.md`) · `test_file_journeys.py`(.equion 파일 시나리오 FJ) · `test_ast_formula.py` · `test_100_equations.py` · `test_error_equations.py` · `test_docs.py`. 모두 예제 자료·합성 자료로 돈다. 기준값 `fixtures/{stats,estimation,data}_reference.json` — 만드는 `fixtures/make_*_reference.py`는 statsmodels·linearmodels·mpmath가 있는 **별도 환경**에서만(`PYTHONPATH=.`). `uv run pytest`가 파일마다 `test_suite()`를 부른다 |
| `docs/` | **사용자 문서(D27, Markdown 원본)**: `README.md`(첫 페이지) · `start/`(설치·첫 모델·치트시트) · `lectern/`(화면 설명 01~10 — Lectern Studio 의 분석 공간, 쪽마다 '같은 일을 터미널에서', Studio 사용설명서 11.1~11.10으로 끼워진다, D75·D77) · `follow/`(따라하기 1~4 — `.equion` 파일, 가상 나라 자료, 차례마다 **화면에서**와 터미널) · `manual/`(사용설명서 — 파일 명령) · `guide/`(가이드 1~9 — 사람과 상황별, `console` 블록을 실제로 실행) · `tutorial/`(1~9) · `howto/`(레시피) · `explain/`(방정식 문법 `equations.md`·추정·풀이·시나리오·동태·검증·엔진 API) · `reference/`(`api.md` **자동 생성** — `make_api.py` · 명령줄·함수·출력·오류·파일 형식·예제 자료) · `cases/`(Klein형) · `eviews.md` · `en/`. 도구 `build_docs.py`·`make_api.py`. 프로젝트 문서 `DECISIONS.md`(D-번호) · `ROADMAP.md` · 사용자 관점 시험 시나리오 `TEST_SCENARIOS.md` · 방향 전환 제안 `LECTERN.md`(D68~D70) · 그만둔 Desk의 기획 자료 `archive/`. `USER_GUIDE.md`·`EQUATION_GUIDE.md`·`API.md`는 새 위치 안내만 |
| `examples/` | `start/`·`tutorial/` 스크립트와 `notebooks/` — **문서에서 자동 생성**(`build_docs.py`), 손으로 고치지 않는다 |
| `installer/` | **Windows 설치 파일(D70 F5)**: `build.py`(python-build-standalone 런타임 + `uv.lock` 필수 의존성 + equion 휠 → `bin\equion.exe`(distlib 실행기·상대 shebang) → Inno Setup `equion.iss`) · `smoke.py`(임시 폴더에 조용히 설치 → 쓰기 → 제거, PATH는 처음 값과 견줌). 결과 `installer/dist/`는 git 제외 |
| `.github/` | `workflows/ci.yml`(locked 3 OS × py3.12~3.14 · minimal · lowest · latest · audit — 지금은 꺼 둠) · `release.yml`(태그 → 휠·설치 시험, PyPI는 `PYPI_PUBLISH` 변수로만) · `pages.yml` + `pages/`(릴리스 발행 → samiblog.cloud/equion/ 소개·내려받기 페이지 — D72, 블로그 메뉴를 바꾸면 틀의 메뉴도) · `dependabot.yml` |
| `out/` · `WT/` | CLI 보고서 `out/<실행ID>/` · 워크파일 `.eqw/`·Work Table `.wt/` 번들(자동 생성·git 제외) |
| 루트 파일 | `README.md`(저장소 소개) · `README.en.md`(English) · `LICENSE`(MIT) · `THIRD-PARTY-NOTICES.md`(포함한 외부 자료 고지 — 수치표·plotly.js) · `CHANGELOG.md` · `CLAUDE.md` · `VERSION` · `pyproject.toml` · `uv.lock` · `.python-version` · `.gitignore` · `.gitattributes`(줄바꿈 LF) |

## 방정식 파일 규칙

한 줄에 한 방정식. `#` 이후는 주석(인라인 포함). 문법 전체는 `docs/explain/equations.md`(함수 표 `docs/reference/functions.md`).

- **분류(parser.classify_line)**: 최상위 `=` 없음 → 추정식, `=` 있고 계수 `c(n)` 없음 → 항등식,
  `=`와 `c(n)` → NLS 추정식. **등호 양옆 공백 무관.** `c`(상수항) 유무로 분류하지 않는다.
- **항 분리**: 괄호 밖 공백만 구분자(괄호 안 공백 자유). 단독 연산자는 앞뒤를 잇는다.
- **목표변수**: 좌변의 첫 변수(EViews 규칙). 항등식 좌변도 식이어도 된다(`log(X) = ...`).
- 시계열: `.t(-N)`=`X(-N)`, `.qoq`/`.yoy`(주기별 시차: 분기4·월12·연1)/`.gr(N)`/`.diff`/`.ma(N)`,
  `d(x,n,s)`·`dlog`, `@pc/@pch/@pca/@pcy/@pchy/@movav/@movsum`, `^`=`**`. 연간은 `.qoq` 금지.
- 지시자: `@seas`(분기 `_Q*`·월 `_M*`, 연간 오류)·`@trend`·`@d(P)`·`@step(P)`(주기별 시점 표기),
  `.t(-1 to -2)`/`X(-1 to -2)` 시차범위, `@smpl`, `@def`, 추정법 `@inst`·`@coef`·`@start`.
- **변수명 대소문자 무시**(`canonicalize_columns`, EViews 시차 표기 포함). 대소문자만 다른 중복
  열은 `Data.load` 시 경고. 함수명과 같은 변수명·`C` 변수는 불가 — 식·시리즈 이름에 쓰면 오류(`parser.reserved_name_error`),
  그런 열이 든 파일은 열 때 경고. 방정식 파일은 UTF-8(BOM 무관), cp949는 경고하고 읽는다(`data.io.read_text`).

## 엔진 v3 핵심 (parser → IR → system)

- **추정과 풀이는 같은 IR을 쓴다.** IR은 모든 시계열 연산을 시차 잎 산술식으로 전개한 것이라
  "실측을 넣은 컴파일 잔차 = OLS 잔차"가 구조적으로 성립해야 한다. `ir.py`·`parser.py`·
  `compiler.py`를 고치면 `tests/test_engine.py` A·B절(번역 일관성)이 반드시 통과해야 한다.
- **보안**: 사용자 텍스트는 파서의 허용 목록을 통과해야만 IR이 된다. 생성 코드는 변수 이름 대신
  색인만 쓰고 builtins 없이 실행된다. 새 연산·함수를 추가할 때도 허용 목록 방식을 유지할 것
  (`AT_FUNCTIONS` 등록 + `ir._Builder.apply_function` 전개 규칙).
- **실패 정책**: 미수렴 블록은 기본 `on_fail='actual'`(실측 대체·`fallback` 표시), 입력 결측은
  `on_missing='exclude'`(그 식만 그 기간 제외·`partial`). 실패 해를 다음 기간 시차로 흘려보내지
  않는 것이 핵심 불변식이다. 통계는 고정·대체된 변수-기간을 제외한다.

## 워크파일 API·확장 원칙 (DECISIONS D2~D14)

- **라이브러리 진입점은 워크파일 API**(`eqn.wfopen` → `wf.smpl` → `wf.equation(…).ls(…)` → `wf.model(…)` →
  `m.scenario(…)`/`m.solve()`). 엔진 API(`WorkTable`/`Model`/`Equation`)는 그 아래 층으로 유지한다.
  표본(smpl)은 추정·풀이·genr·그래프의 기본 구간, 풀이 결과는 별칭 시리즈(`X_0`, `X_1`)로 워크파일에.
- **Python 완전 연동(D14)**: 새 기능은 pandas·numpy 객체를 받고 돌려준다. 별도 스크립트 언어를 만들지 않는다.
- **의존성(D17)**: 회귀·검정·수치표는 자체 구현(`equion/stats`). 새 필수 의존성은 결정 기록(D-번호)으로만, 외부 자료(표)를
  옮기면 `THIRD-PARTY-NOTICES.md`에 고지. 시간 인덱스 연산은 `data/periods.py`만 거친다. 외부 결과와 비교하는 기준값은
  `tests/fixtures`에 고정하고, 외부 구현이 부정확한 곳(예: 재귀 잔차 갱신 공식)은 독립 계산과 비교한다.
- **명령줄(D5·D6·D15)**: 스크립트는 평범한 Python(`eqn.params`로 매개변수, `--smpl`은 새 워크파일 표본과
  `smpl` 매개변수). 종료 코드 0 성공·1 스크립트 오류·2 풀이 실패(`--fail-on`)·3 입력 오류(사용법 오류 포함)는
  자동화 약속이라 바꾸지 않는다. 보고서 `manifest.json`은 `format: equion-run`·`format_version` — 필드를
  바꾸면 버전을 올린다. 새 입력·출력 경로를 만들면 `runtime.record_input`/`record_output`을 부를 것.
- **하위 사용자 호환**: 비공개 저장소 `macro_model`(한국 모델)이 이 패키지를 판 번호로 쓴다. 공개 API·방정식 문법·
  번들/워크파일 형식을 바꾸면 `CHANGELOG.md`에 적고, 옛 형식은 계속 읽는다.
- **EViews 관련 법적 원칙(D13)** — 지킬 것: 'EViews' 이름·로고를 제품·앱·패키지·아이콘에 쓰지 않는다,
  EViews 설명서·도움말 문장·예제·화면·아이콘을 복사하지 않는다(문서·출력 표는 우리 말로), EViews 프로그램
  역설계나 `.wf1` 같은 비공개 형식 역설계를 하지 않는다, `.prg` 문법 실행기를 만들지 않는다. 기능·방법·
  명령 이름을 Python으로 다시 구현하는 것과 사실에 맞는 비교·상표 고지는 괜찮다. 앱 화면은 lectern을 따른다.

## 작업 시 주의

- **실제 자료를 이 저장소에 넣지 않는다**(D30). 시험·문서·docstring 예제는 `eqn.datasets` 또는 코드로 만든 합성 자료만 쓴다.
- 수치 코어(`formula/parser.py`·`formula/ir.py`·`system/*`·`estimation/equation.py`·`stats/*`)를 바꾸면
  `tests/test_engine.py`(131)·`tests/test_stats.py`(191) + 레거시 시험 2종(`test_ast_formula`·`test_100_equations`)과
  `tests/test_docs.py`(문서 출력)를 다시 돌린다. OLS 계산 순서는 0.5.0까지의 외부 패키지 경로와 같다 — 바꾸지 말 것
  (하위 사용자의 기준선이 바이트 그대로여야 한다). 회귀 비교는 **허용오차**로.
- 엔진은 방정식 내용을 바꾸지 않는다.
- **문서(D27)**: 공개 함수·메서드를 더하거나 바꾸면 docstring(요약·매개변수·돌려주는 것·오류·예 `>>>`·관련 — `docs/reference/README.md`)을
  쓰고 `python docs/make_api.py`. 출력이 바뀌는 코드를 고치면 `python docs/build_docs.py`로 문서 출력·`examples/`를 다시 채우고
  바뀐 숫자를 검토한다(출력은 손으로 고치지 않는다). 새 기능의 완료 기준: 코드 + 시험 + docstring 예제 + 튜토리얼·해설의 절 + 필요한 레시피.
  메시지·표를 바꾸면 `docs/reference/errors.md`·`outputs.md`도 다시 만들어진다(빌드).
- 결과 CSV·번들·보고서는 **cwd 기준** `HS/`·`WT/`·`out/`에 저장된다(`WT/`·`out/`은 git 제외).

## 다음 단계 (참고)

- **0.8.0(2026-11-11 — 개발 계획 단계 E 끝)**: E1 프로젝트·조립 · E2 자료 정의·회차 · E3 작업 명령·기록 · E4 분석·노트·보고서 ·
  E5 Equion 스크립트(`.eqs`)·재연 · E6 안내·문서. 0.9: 비선형 추정(D64 — 만듦). scikit-learn 확장은 이번에 넣지 않는다(사용자 지시).
  외부 DB 연동(ECOS·KOSIS 받기)은 하지 않는다(D63 — 원자료는 사람이 받아 넣는다). Windows 10·WebView2 없는 PC는 대상이 아니다(D63).
- **공개 전 확인(D30)**: 이름 상표(D16 — KIPRIS·USPTO). 공개 뒤 `macro_model`은 이 저장소의 태그를 가져다 쓰고 패키지 코드를 지운다.
- **새 방향(2026-12-20, D68~D70 — `docs/LECTERN.md`)**: 명령줄(AI 우선) + Lectern 추가 기능(Equion 탭), 작업 단위 `.equion`.
  단계: F0 결정·정리(Desk 걷기) → F1 `.equion` 판 1 → F2 파일 중심 명령줄 → F3 작업 프로세스 규약(`equion serve --stdio`) →
  F4 Lectern Equion 탭(Lectern 저장소 `D:\Works\lectern` — 그쪽 CLAUDE.md의 원칙·시험을 따르고 결정 기록에 원칙 1·5의 예외를 적는다) →
  F5 설치·등록(`equion lectern install`) → F6 문서·출시. **F0~F6 모두 마침(2026-12-20, equion 0.10.0 · Lectern 0.131.0 — Lectern D249)**.
  **화면을 자료로(D74, 2026-12-21 — equion 0.11.0 · Lectern 0.134.0 · Lectern D252)**: 그 뒤로 equion의 새 기능·흐름(화면·폼·미리보기·알림·요청 글)은
  `equion/cli/ui.py`의 화면 낱말 안에서 만들고 Lectern은 고치지 않는다. 낱말이 모자라면 Lectern에 낱말을 더하는 결정 기록과 함께, 옛 화면에는 대체 낱말.
  Lectern이 새 equion과 맞는지는 `installer/lectern_check.py`(옆 저장소의 Equion 화면 점검을 이 equion으로).
  **설명서와 스킬도 equion이 낸다(D75, 2026-12-21 — equion 0.11.1 · Lectern 0.135.0 · Lectern D253)**: Lectern 사용설명서의 8장 'Equion' 아래(8.1…)는
  `docs` 요청의 문서를 묶음 차례로 끼운 것이고, 설정 'AI 도구'의 'Equion 스킬'은 등록의 `skill` 폴더를 견준다 — 설명서·따라하기·스킬을 고쳐도 Lectern은 그대로.
  Lectern의 화면 시험은 그 저장소의 `tools/edges/equion.py`·`scen_131.py`(실제 equion을 `EQUION_EXE` → PATH → 옆 저장소 `.venv` 차례로 찾는다).
  **객체 중심(D76, 2026-12-22 — equion 0.12.0)**: 고른 것으로 할 일을 `equion/cli/objects.py`의 표 하나(`VERBS`)가 정하고, 메뉴·Lectern의 오른쪽 메뉴·객체 화면·
  `verbs` 명령(Claude)이 같은 표를 본다. 요청 `objects`·`verbs`·`line`(빠른 실행 줄 — `cli/quick.py`)·`complete`(제안·흐린 글자·설명 줄)·`history`·화면 `object`. Lectern 쪽(객체 목록·여럿 고르기·오른쪽 메뉴·
  객체 화면·메인 화면 맨 아래의 긴 명령 줄, 낱말 다섯)은 넘긴 글 `docs/LECTERN_OBJECTS.md`로 Lectern 세션이 만들었다(Lectern 0.137.0 · Lectern D255) — 이제 새 할 일은 표에 한 줄.
  CI는 2026-11-12부터 꺼 두었다(사용자 지시 — 로컬 시험으로 확인).
- **그만둔 것**: 데스크톱 앱 Equion Desk(D28~D67의 화면 부분) — `0.2.0rc3`(사전 릴리스)에서 멈춤, 코드는 태그 `desk-v0.2.0rc3`.
  Desk에서 옮겨 쓸 것: 작업 프로세스·등록부 폼·md 렌더러·'Claude에게 맡기기' 요청 글·설치본 만들기(런타임 묶기 — D39).
- **엔진 후속(선택)**: Model의 `.wt` 역참조 → 주기 값객체, `compare_and_plot`/`show_hs_summary` 본문의 reporting 완전 이관,
  시나리오 결과 번들 저장.
