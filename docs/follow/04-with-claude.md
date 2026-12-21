# 따라하기 4. Claude와 대화하며 분석하기

Equion의 명령줄은 사람도 쓰지만 주로 Claude(Claude Code) 같은 AI가 사람과 이야기하며 칩니다. 이 장은 Claude에게 안내를 주는 법과, 대화 한 번이 어떤 명령과
보고로 이어지는지를 보여 줍니다.

## 1. Claude에게 안내 주기

Claude는 처음에 Equion의 작업 안내를 읽어야 합니다. 안내에는 지킬 것, 파일 동작 표, 분석 표, 보고 꼴이 들어 있습니다.

Lectern 에서 Claude 에게 맡길 때는 따로 할 일이 없습니다. Equion 화면 머리의 **Claude 에게 맡기기** 가 터미널에 넣는 요청 글이 'equion guide 를 읽고' 로 시작해서, Claude 가 그 자리에서 설치된 판의 안내를 읽습니다.

터미널에서 Claude 가 읽는 안내의 자리는 이렇게 봅니다.

```console
$ equion guide --path
```
<!-- out -->
```text
$ equion guide --path
equion\help\guide.md
```

Claude Code를 쓴다면 스킬로 설치해 두면 Equion이 나오는 대화마다 Claude가 알아서 읽습니다. 사람이 원할 때 한 번만 합니다.

Lectern 설정 › **AI 도구** › '… 에 Lectern 알려 주기' 에 **Equion 스킬** 줄이 있습니다 (Lectern 0.135.0 이상). 상태가 '없음' 이면 **모두 맞추기** 로 넣습니다 — Claude Code 뿐 아니라 Lectern 이 아는 다른 AI 도구에도 들어가고, equion 을 새 판으로 올려 스킬이 바뀌면 Lectern 이 알립니다.

터미널에서 한 줄로 넣을 수도 있습니다 — Claude Code 의 개인 스킬 폴더에 들어갑니다.

<!-- skip -->
```console
$ equion guide skill --install user
```

대화를 시작할 때는 이렇게 말하면 충분합니다.

> 터미널에서 `equion guide`를 읽고, 나라.equion으로 소비함수를 같이 봐 줘.

## 2. 대화 한 번 — 무엇이 일어나나

사람의 말과 Claude가 치는 명령을 차례로 적었습니다. 아래 명령은 실제로 실행한 것이고 결과는 그대로입니다.

**사람**: 가상 나라 분기 자료로 소비함수를 2SLS로 추정해 줘. 코로나 전까지만.

Claude는 먼저 파일을 만들고(이미 있으면 개요와 한 일부터 읽고) 표본을 정한 뒤 추정합니다. 계수는 JSON으로 받아 정확히 읽습니다.

**화면에서** — Lectern 의 Equion 탭과 터미널

1. 사이드바의 **Equion** 탭 → **+** → **예제로 연습** → **가상 나라 — 분기 (macro_q)** → 파일 이름을 `대화` 로 고쳐 → **대화.equion 만들기**.
2. 머리 오른쪽의 **Claude 에게 맡기기** — 오른쪽 터미널의 입력 줄에 'Equion 파일 @대화.equion 로 일해 줘 — 먼저 equion guide 를 읽고 … 본 뒤: ' 가 들어갑니다.
3. 콜론 뒤에 '가상 나라 분기 자료로 소비함수를 2SLS 로 추정해 줘. 코로나 전까지만.' 을 이어 적고 Enter.
4. Claude 가 명령을 칠 때마다 Equion 화면 머리의 고친 차례가 오르고, 사이드바에 **eq_cp** 가 더해집니다.

**Claude 가 치는 명령** — 실제로 실행한 것이고 결과는 그대로입니다.

```console
$ equion new 대화.equion --example macro_q
$ equion 대화.equion smpl 1985Q1 2019Q4
$ equion 대화.equion est eq_cp "dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))" --json
```
<!-- out -->
```text
$ equion new 대화.equion --example macro_q
# 대화.equion — 대화

분기 1980Q1~2024Q4 · 시리즈 15개 · 객체 0개 · 표본 1980Q1~2024Q4 · 고친 차례 1.

## 시리즈

표 1. 시리즈 15개

| 이름 | 단위 | 설명 | 값이 있는 기간 | 마지막 값 |
|---|---|---|---|---|
| Y | 가상 단위(2015년 Y = 1,000) | 실질 생산(GDP) — 연율 | 1980Q1~2024Q4 | 1,256.5520 |
| CP | 가상 단위(2015년 Y = 1,000) | 실질 민간소비 — 연율 | 1980Q1~2024Q4 | 866.2440 |
| I | 가상 단위(2015년 Y = 1,000) | 실질 총투자 — 연율 | 1980Q1~2024Q4 | 232.0990 |
| G | 가상 단위(2015년 Y = 1,000) | 실질 정부지출 — 연율 | 1980Q1~2024Q4 | 215.9190 |
| X | 가상 단위(2015년 Y = 1,000) | 실질 수출 — 연율 | 1980Q1~2024Q4 | 141.0850 |
| M | 가상 단위(2015년 Y = 1,000) | 실질 수입 — 연율 | 1980Q1~2024Q4 | 196.9390 |
| SD | 가상 단위(2015년 Y = 1,000) | 통계 불일치 = Y − (CP + I + G + X − M) | 1980Q1~2024Q4 | -1.8560 |
| P | 지수(2015 = 100) | 생산 물가(디플레이터) | 1980Q1~2024Q4 | 130.0580 |
| CPI | 지수(2015 = 100) | 소비자물가(계절조정) | 1980Q1~2024Q4 | 133.5520 |
| R | % | 정책금리 | 1980Q1~2024Q4 | 4.6400 |
| RL | % | 장기금리(10년) | 1980Q1~2024Q4 | 4.3300 |
| U | % | 실업률(계절조정) | 1980Q1~2024Q4 | 4.1200 |
| M2 | 가상 단위(2015년 = 1,000) | 통화량(계절조정) | 1980Q1~2024Q4 | 1,772.0910 |
| POIL | 지수(2015 = 100) | 유가(1986년부터) | 1986Q1~2024Q4 | 145.5660 |
| POP | 백만 명(가상) | 인구 | 1980Q1~2024Q4 | 52.9320 |

## 최근에 한 일

표 2. 최근에 한 일(끝 5개)

| 언제 | 누가 | 명령 | 결과 |
|---|---|---|---|
| 2026-12-20 20:33 | 터미널 | `new '대화.equion' --example macro_q` | 새 파일 — 분기 1980Q1~2024Q4 · 시리즈 15 (예제 자료 macro_q에서) |

$ equion 대화.equion smpl 1985Q1 2019Q4
# 표본 — 대화.equion

표본 1985Q1~2019Q4.

$ equion 대화.equion est eq_cp "dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))" --json
{
  "ok": true,
  "action": "est",
  "file": "대화.equion",
  "changed": true,
  "name": "eq_cp",
  "kind": "equation",
  "spec": "dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))",
  "method": "tsls",
  "target": "dlog(CP)",
  "smpl": [
    "1985Q1",
    "2019Q4"
  ],
  "sample": [
    "1985Q1",
    "2019Q4"
  ],
  "cov": "nonrobust",
  "coefficients": {
    "const": 0.0039219801953752995,
    "dlog(Y)": 0.3241254663698483,
    "dlog(CP(-1))": 0.14414626148746618
  },
  "std_errors": {
    "const": 0.0007079534695380167,
    "dlog(Y)": 0.12930610345739005,
    "dlog(CP(-1))": 0.09656895463610005
  },
  "p_values": {
    "const": 1.4966363367463527e-07,
    "dlog(Y)": 0.013357144958756707,
    "dlog(CP(-1))": 0.13782107265257507
  },
  "statistics": {
    "r_squared": 0.352023901119061,
    "adj_r_squared": 0.3425643960259086,
    "se_regression": 0.004198126125044657,
    "durbin_watson": 2.3076490010676323,
    "n_obs": 140,
    "aic": -1132.202584159672,
    "bic": -1123.377656891844
  },
  "stale": false,
  "revision": 3
}
```

**Claude**: 대화.equion의 eq_cp(revision 3)로 추정했습니다 — 소득 증가율 계수와 표준오차, R², 관측 수를 말하고, 진단을 볼지 묻습니다.

**사람**: 진단도 봐 줘. 문제가 있으면 고쳐.

**화면에서** — Lectern 의 Equion 탭과 터미널

1. 터미널에 '진단도 봐 줘. 문제가 있으면 고쳐.' 라고 이어 말합니다.
2. Claude 가 진단을 마치면 Equion 화면에서도 **분석** › **식 진단 (diag)**, 대상 `eq_cp` 로 같은 표를 볼 수 있습니다.

**Claude 가 치는 명령** — 실제로 실행한 것이고 결과는 그대로입니다.

```console
$ equion 대화.equion an diag eq_cp
```
<!-- out -->
```text
$ equion 대화.equion an diag eq_cp
# 식 진단 — eq_cp (dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1)))

대상 eq_cp (dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))) · 표본 1985Q1~2019Q4.

## 결과

- 진단   Ljung-Box Q(4) p=0.001 · ARCH LM(1) p=0.426 · Jarque-Bera p=0.061
- 5%에서 기각  Ljung-Box Q(4)

## 진단 검정

표 1. 진단 검정

| 검정 | 통계량 | p값 | 5%에서 | 귀무가설 |
|---|---|---|---|---|
| Ljung-Box Q(4) | 17.5940 | 0.0015 | 기각 | 시차 4까지 자기상관이 없다 |
| ARCH LM(1) | 0.6326 | 0.4264 | 기각 못 함 | 시차 1까지 ARCH 효과가 없다 |
| Jarque-Bera | 5.6000 | 0.0608 | 기각 못 함 | 잔차가 정규분포를 따른다 |

## 알아서 한 것

- 파일의 식을 지금 자료로 다시 추정해 진단
```

Claude는 5%에서 기각된 검정을 말하고, 고칠 방법(강건 표준오차 --cov hac, 더미, 표본)을 제안한 뒤 사람이 고르면 그 명령을 칩니다. 사람이 고르지 않은 고침은 하지 않습니다.

**사람**: 무엇을 했는지 정리해서 메모로 남겨 줘.

**화면에서** — Lectern 의 Equion 탭과 터미널

1. 터미널에 '무엇을 했는지 정리해서 메모로 남겨 줘.' 라고 말합니다.
2. 사이드바에 메모 **summary** 가 생기면 눌러 읽습니다.
3. **보기** › **한 일** → **실행** — Claude Code 안에서 친 명령은 '누가' 가 Claude 로 나옵니다.

**Claude 가 치는 명령** — 실제로 실행한 것이고 결과는 그대로입니다.

```console
$ equion 대화.equion memo summary "# 소비함수 점검\n\n2SLS(도구: 정부지출·수출·시차). 진단은 위 표 참고."
$ equion 대화.equion log
```
<!-- out -->
```text
$ equion 대화.equion memo summary "# 소비함수 점검\n\n2SLS(도구: 정부지출·수출·시차). 진단은 위 표 참고."
# 소비함수 점검

2SLS(도구: 정부지출·수출·시차). 진단은 위 표 참고.

$ equion 대화.equion log
# 대화.equion — 한 일

한 일 4개 가운데 끝 4개.

## 한 일

표 1. 한 일

| 언제 | 누가 | 명령 | 결과 |
|---|---|---|---|
| 2026-12-20 20:15 | 터미널 | `new '대화.equion' --example macro_q` | 새 파일 — 분기 1980Q1~2024Q4 · 시리즈 15 (예제 자료 macro_q에서) |
| 2026-12-20 20:15 | 터미널 | `smpl 1985Q1 2019Q4` | 표본 1985Q1~2019Q4 |
| 2026-12-20 20:15 | 터미널 | `est eq_cp 'dlog(CP) c dlog(Y) dlog(CP(-1)) @inst dlog(G) dlog(X) dlog(CP(-1)) dlog(Y(-1))'` | TSLS dlog(CP) — n=140, R²=0.3520 |
| 2026-12-20 20:15 | 터미널 | `memo summary '# 소비함수 점검\n\n2SLS(도구: 정부지출·수출·시차). 진단은 위 표 참고.'` | 메모 summary: 소비함수 점검 |
```

한 일에는 누가 했는지가 남습니다. Claude Code 안에서 친 명령은 '누가'가 Claude, Lectern에서 한 일은 Lectern, 사람이 터미널에서 친 것은 터미널입니다.
이 문서의 예는 터미널로 실행해 '터미널'로 찍혔습니다.

## 3. Claude가 지키는 것

- 계산은 늘 명령으로 합니다. 파일의 JSON을 손으로 고치지 않습니다.
- 결론에는 파일과 객체 이름, 고친 차례를 붙입니다("대화.equion의 eq_cp, revision 3").
- 대화를 이어받으면 개요(show)와 한 일(log)부터 읽고, 이미 한 계산은 다시 하지 않습니다.
- 자료가 바뀌어 결과가 낡았으면 알리고, 다시 계산하라고 할 때만 다시 합니다.
- 오류가 나면 메시지(--json이면 JSON 하나)를 읽고 고칩니다. 같은 실수를 되풀이하지 않습니다.

## 4. 사람이 함께 볼 때

Claude가 고친 파일은 사람이 Lectern의 Equion 탭에서 바로 봅니다 — 설치 파일이 등록하고, 아니면 equion lectern install 한 번([Lectern 에서 — 탭과 화면](../lectern/01-screen.md) · [사용설명서 7장](../manual/README.md#7-lectern에서)). 사람이 탭에서 고치는 동안 Claude가 명령을 치면, 파일의
자물쇠가 차례를 맞춰 두 고침이 모두 남습니다. 오래 기다려야 하면 Claude는 '다른 쪽이 고치는 중'이라는 오류를 받고 잠시 뒤 다시 합니다.

반대로 사람이 폼을 채우는 사이 Claude가 파일을 고쳤으면, 탭은 실행하지 않고 파일이 바뀌었다고 알립니다. 다시 읽고 실행하면 Claude가 고친 것 위에 사람의 일이 쌓입니다.
탭의 'Claude 에게 맡기기'는 그 파일(이나 고른 식·모형)로 일하라는 요청 글을 터미널에 넣습니다 — 뒤에 할 일을 이어 쓰고 Enter를 누릅니다.

자세한 것은 [Lectern 에서 — Claude 와 함께](../lectern/08-claude.md)와 [메모 · 한 일 · 함께 쓰기](../lectern/07-records.md)에 있습니다.

## 다음

- [사용설명서](../manual/README.md) — 동작과 선택지, 문제 해결
- [Lectern 에서](../lectern/01-screen.md) — Equion 탭의 화면 설명 열 쪽
