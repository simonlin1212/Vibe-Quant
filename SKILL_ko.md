[简体中文](SKILL.md) · [English](SKILL_en.md) · **한국어**

> [Vibe-Quant 공식 사이트](https://www.vibe-quant.com/) · Simon 林 · X [@linsizhen](https://x.com/linsizhen) · [simonlin0423@gmail.com](mailto:simonlin0423@gmail.com)

# Vibe-Quant V1.0

`vibe_quant/catalog.json`이 있는 프로젝트 최상위 폴더를 찾으세요. 이 안내 파일만 설치되어 있다면 사용자에게 다운로드한 Vibe-Quant 폴더를 열어 달라고 요청하세요. 모든 명령은 그 폴더에서 실행하세요.

1. [AGENTS_ko.md](AGENTS_ko.md)를 읽고 `skills/`에서 목적에 맞는 작업 하나를 선택하세요. 처음이라면 `python3 -m vibe_quant ui`로 로컬 화면을 여세요. 내보낸 설정을 재현하려면 [로컬 API](docs/api_ko.md)와 [백테스트 기준](docs/backtest_ko.md)을 읽은 뒤 사용자 파일로 `python3 -m vibe_quant backtest --config local/strategy.json`을 실행하세요.
2. 내장 예제는 `python3 -m vibe_quant backtest --strategy 1 --data demo`로 실행하세요. 1은 VQ 번호의 숫자 부분으로 바꾸세요. 실제 시세는 `data list`에서 사용자 데이터 세트를 확인하고 `demo` 대신 확인된 ID를 넣으세요. 일봉 백테스트 전에는 [과거 데이터 안내](docs/history_ko.md)에 따라 기간, 종목군, 사용 가능한 팩터 및 사전 계산 기간을 확인하세요. 실제 시세로 특정일 종목을 선별하려면 `python3 -m vibe_quant show 1`에 해당 전략 번호를 넣으세요. 입력 범위와 날짜를 확인하고 `strategy.can_fetch`가 참일 때만 `fetch`로 직접 조회하세요. 나머지 항목은 [데이터 안내](docs/data_ko.md)를 보고 A-Stock-Data에서 보완할 수 있는지 확인하세요. 확보하지 못한 항목은 이유를 설명하세요.
3. 후보 순위의 근거와 한계를 하나 이상 제시하세요. 가상 표본, 로컬 시뮬레이션, 특정일 입력값과 웹사이트의 공개 백테스트를 구분하세요. 실제 주문은 하지 마세요.

> [Vibe-Quant 저장소 및 의견 보내기](https://github.com/simonlin1212/Vibe-Quant)
