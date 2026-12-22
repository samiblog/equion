# 설치
<!-- no-export -->

Equion은 Python 3.12 이상에서 돕니다. 필수 의존성은 numpy·pandas·scipy·openpyxl·tomlkit뿐이고, 회귀·검정은 패키지 안에서
직접 계산합니다(외부 통계 패키지 없음). 아직 PyPI에 올리지 않았으므로 저장소에서 설치합니다. Windows에서 Python 없이 쓰려면
설치 파일이 있습니다(아래 '설치 파일로').

## 설치 파일로 (Windows)

릴리스에 첨부한 `equion-<판>-setup.exe`는 Python 런타임까지 묶은 사용자별 설치 파일입니다(관리자 권한 없음, 설치하면 약 220MB).
PC에 Python이 없어도 되고, 있어도 그 설정을 읽지 않습니다. 화면까지 함께 쓰려면 이 파일 대신 Lectern Studio 를 설치합니다 — equion 이 들어 있습니다. 설치하며 두 가지를 고릅니다.

- **PATH에 넣기**(기본으로 켜짐): 터미널(PowerShell·cmd·Git Bash)에서 `equion` 명령이 찾힙니다 — 터미널의 Claude Code도 이 명령을 씁니다.
  새로 연 터미널부터 적용됩니다.
- **옛 Lectern(0.131~0.137)에 등록**(기본으로 꺼짐): `equion lectern install`을 대신 해 줍니다 — Lectern을 다시 켜면 사이드바에 Equion 탭이 생깁니다. Lectern 0.138부터 이 화면은 Lectern Studio의 분석 공간으로 옮겨 가 등록이 필요 없습니다.

제거는 Windows의 '설치된 앱'에서 합니다. PATH에서 빠지고, Lectern 등록도 이 설치의 것이면 함께 지워집니다(다른 곳에 설치한
equion의 등록은 그대로). 만든 `.equion` 파일은 그대로 남습니다. 설치 파일은 저장소에서 `uv run python installer/build.py`로
만듭니다(Inno Setup 6 필요 — 시험은 `installer/smoke.py`).

## 저장소에서 쓰기(권장 — 이 저장소의 개발 환경)

[uv](https://docs.astral.sh/uv/)가 저장소의 `uv.lock`에 적힌 정확한 판으로 환경을 만듭니다.

```bash
uv sync
```

```bash
uv run python -c "import equion as eqn; print(eqn.__version__)"
```

노트북은 `uv run jupyter lab`(개발 의존성에 커널이 들어 있다), 명령줄은 `uv run equion …`으로 씁니다.
선택 기능(옛 워크파일을 읽는 pyarrow, plotly 그림 객체)까지 빼고 코어만 쓰려면 `uv sync --no-dev`.

## 다른 환경에 설치

```bash
pip install "equion @ git+https://github.com/samiblog/equion"
```

```bash
pip install "equion[all] @ git+https://github.com/samiblog/equion"
```

받아 둔 저장소가 있으면 경로로도 됩니다(`pip install "/path/to/equion[all]"`). 정해진 판을 쓰려면 태그를 붙입니다
(`pip install "equion @ git+https://github.com/samiblog/equion@v0.10.0"`). 릴리스에 첨부한 휠 파일(`.whl`)도 `pip install 파일`로 됩니다.

`[parquet]`은 0.6.0까지의 판이 저장한 워크파일(parquet)을 읽을 때, `[plot]`은 plotly `Figure` 객체가 필요할 때입니다.
그래프 html은 plotly 없이도 만들어집니다(그래프 그리는 스크립트를 패키지에 넣어 두었다). 그림 파일(png·svg)로 저장하려면
plotly와 kaleido가 필요합니다.

## 확인

```bash
equion info
```

판과 실행 환경(numpy·pandas·scipy 판, BLAS, 스레드)이 나오면 됩니다. Python에서는:

```python
import equion as eqn

print(eqn.__version__)
print(eqn.datasets.names())        # 문서 예제가 쓰는 예제 자료
```
<!-- out -->
```text
0.13.0
['klein_like', 'macro_a', 'macro_m', 'macro_q', 'toy_a', 'toy_m', 'toy_q']
```

## 다음

[30분 첫 모델](first-model.md)로 바로 시작하거나, [튜토리얼](../tutorial/README.md)을 차례로 따라가세요.
수치가 마지막 자리에서 다를 수 있다는 점(BLAS·CPU 차이)은 [검증 보고서](../explain/validation.md)를 보세요.
