<p align="center"><a href="README.md">简体中文</a> | <a href="README_en.md">English</a> | <b>한국어</b></p>
<h1 align="center">Vibe-Quant</h1>
<p align="center">
  <b>Vibe-Quant를 다운로드하고 AI 에이전트를 나만의 퀀트 연구원으로 활용하세요.</b><br>
  V1.2 · 중국 A주 · 오프라인 예제 · 데이터 정제 · 멀티팩터 종목 선정 · 일봉 백테스트 · 커뮤니티 토론
</p>
<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Personal%20Use%20Only-1778B6.svg" alt="개인 비상업적 사용 전용"></a>
  <img src="https://img.shields.io/badge/Python-3.9%2B-3572A5.svg" alt="Python 3.9+">
  <a href="https://github.com/simonlin1212/Vibe-Quant/stargazers"><img src="https://img.shields.io/badge/Star_on-GitHub-24292F.svg" alt="Star on GitHub"></a>
  <a href="strategies/README.md"><img src="https://img.shields.io/badge/strategies-41-008D83.svg" alt="전략 41개"></a>
  <a href="docs/backtest_ko.md"><img src="https://img.shields.io/badge/factors-65-007B74.svg" alt="팩터 65개"></a>
</p>
<p align="center">
  <a href="https://www.vibe-quant.com/"><b>공식 사이트</b></a> · <a href="https://www.vibe-quant.com/community/"><b>전략 커뮤니티</b></a><br>
  <a href="#주요-기능">주요 기능</a> · <a href="#빠른-시작">빠른 시작</a> · <a href="#ai-에이전트">AI 에이전트</a> · <a href="#전략-실험">전략 실험</a> · <a href="#과거-데이터">과거 데이터</a> · <a href="#결과-공유">결과 공유</a> · <a href="#개발-참여">개발 참여</a> · <a href="CHANGELOG.md">변경 이력</a>
</p>

<p align="center">
  <a href="https://www.vibe-quant.com/"><img src="assets/home.gif" width="100%" alt="Vibe-Quant 공식 사이트에서 빨간색과 초록색 캔들이 3D 지구를 도는 애니메이션 보기"></a>
</p>

## 주요 기능

**Vibe-Quant는 AI 에이전트가 내 컴퓨터에서 바로 사용할 수 있는 중국 A주 백테스트 시스템입니다.** Codex, Claude Code 또는 WorkBuddy에서 이 저장소를 열고 원하는 종목 선정 방식을 평소 쓰는 말로 설명해 보세요. 에이전트가 아이디어를 규칙으로 정리하고 백테스트를 실행한 뒤 결과를 설명해 줍니다. 코드를 작성하지 않고도 브라우저에서 직접 설정을 바꾸고 차트를 확인할 수 있습니다.

| 화면 | 할 수 있는 일 |
|---|---|
| **데이터** | 중국 A주 공개 일봉 데이터를 받거나 내 CSV 파일을 불러오고, 시세를 갱신한 뒤 데이터 정제 보고서를 확인합니다. |
| **전략 목록** | 소형주, 고배당 저변동성 등 [7개 유형의 공개 전략 41개](strategies/README.md) 중 하나를 골라 종목 선정 규칙을 살펴봅니다. 바로 백테스트를 실행하거나 에이전트에게 줄 작업을 복사할 수 있습니다. |
| **팩터** | **내장 팩터 65개**의 계산식과 필요한 거래일 수를 살펴보고 현재 데이터로 계산할 수 있는 팩터를 확인합니다. |
| **전략 설계** | 대상 종목군과 선별 조건을 정하고 팩터별 가중치, 보유 종목 수, 리밸런싱 주기와 거래 비용을 설정합니다. |
| **백테스트 보고서** | 전략과 벤치마크의 누적 수익률 곡선을 비교하고 최대 낙폭과 월별 수익률, 보유 종목, 개별 체결 내역과 미체결 사유를 확인합니다. |

**다음 문장을 에이전트에게 보내 첫 백테스트를 실행해 보세요**

> 저장소에 포함된 가상 데이터로 고배당 저변동성 전략(VQ03)을 오프라인에서 백테스트해 줘. 다른 조건은 그대로 두고 리밸런싱 주기만 매월과 매주로 바꿔서 누적 수익률, 최대 낙폭, 체결 건수와 총비용을 표 하나로 비교해 줘.

![가상 시세로 계산한 누적 수익률 곡선, 낙폭, 월별 수익률을 보여 주는 Vibe-Quant 작업 화면](assets/workbench_ko.png)

## 빠른 시작

**Python 3.9 이상**이 필요합니다. Python 표준 라이브러리만 사용하므로 다운로드한 뒤에는 회원 가입이나 모델 API 키 없이 오프라인으로 예제를 실행할 수 있습니다.

처음 열면 브라우저의 언어 설정을 따릅니다. 오른쪽 위에서 **简体中文 / English / 한국어** 중 하나를 선택하면 브라우저가 기억합니다. 언어를 바꿔도 입력한 설정과 백테스트 결과는 유지됩니다. 명령줄 메시지, 개별 전략 문서와 커뮤니티 원문은 주로 중국어로 제공됩니다.

1. GitHub에서 **Code → Download ZIP**을 선택해 압축을 풀거나 저장소를 복제합니다.
2. macOS에서는 `启动.command`, Windows에서는 `启动.bat`을 더블 클릭합니다. 또는 `vibe_quant` 폴더가 있는 디렉터리에서 다음 명령을 실행합니다.

```bash
python3 -m vibe_quant ui
```

Windows에서는 예제의 `python3`을 `py -3`으로 바꿔 실행하세요. 기본 주소는 [127.0.0.1:8765](http://127.0.0.1:8765/)입니다. 사용하는 동안 터미널을 열어 두고, 서버를 종료할 때 Ctrl+C를 누르세요.

**첫 체결 내역을 확인해 보세요.** 상단에서 **가상 데이터**를 선택하고 **전략 목록** 검색창에 `VQ01`만 입력합니다. 검색 결과에서 **소형주 이동평균 회귀**를 선택한 뒤 **현재 데이터로 백테스트**를 누릅니다. 계산이 끝나면 **백테스트 보고서** → **보유 종목 및 체결 내역** → **체결**로 이동합니다. 기본 설정으로 실행했다면 첫 행이 아래와 일치합니다.

| 신호 발생일 | 모의 체결일 | 가상 종목 코드 | 구분 | 수량(주) | 체결가(위안) | 거래 비용(위안) |
|---|---|---|---|---:|---:|---:|
| 2021-12-27 | 2021-12-28 | 990005 | 매수 | 2,800 | 8.76 | 7.36 |

전 거래일 장 마감 데이터로 신호를 생성하고 다음 거래일 시가를 기준으로 체결을 시뮬레이션합니다. 주문이 체결되지 않은 이유는 **미체결**에서 확인할 수 있습니다. [입문 실습](docs/start.md) · [체결 및 평가 기준](docs/backtest_ko.md)

## AI 에이전트

[에이전트 연결 안내](AGENTS_ko.md) · [기본 스킬](SKILL_ko.md) · [Claude Code 시작 안내](CLAUDE.md) · [로컬 API](docs/api_ko.md) · [데이터 출처](docs/data_ko.md)

Codex, Claude Code 또는 WorkBuddy에서 저장소를 열고 아래 내용을 복사해 요청하세요. 브라우저와 명령줄, AI 에이전트가 모두 같은 백테스트 엔진을 사용합니다.

> 먼저 AGENTS_ko.md를 읽어 줘. 가상 데이터만 사용해서 VQ01의 특정일 종목 선별과 과거 기간 백테스트를 오프라인으로 실행해 줘. 특정일 종목 선별에서는 990005를 이미 보유하고 있다고 가정하고, 어떤 종목이 선정되고 어느 종목이 빠지는지 설명해 줘. 이어서 백테스트의 첫 거래에서 신호 발생일, 체결일, 거래 비용을 확인해 줘. 두 실험의 표본을 구분해 한국어로 답하고 해당 전략의 커뮤니티 토론 링크도 첨부해 줘. 네트워크에 접속하거나 주문을 내지 마.

[에이전트 작업 6가지](AGENTS_ko.md)는 [전략 설계](skills/strategy-builder/SKILL_ko.md), [전략 검토](skills/strategy-review/SKILL_ko.md), [백테스트 해석](skills/backtest-analysis/SKILL_ko.md), [매개변수 비교](skills/strategy-optimizer/SKILL_ko.md), [거래량 분석](skills/daily-review/SKILL_ko.md), [팩터 연구](skills/factor-research/SKILL_ko.md)입니다. 직접 확인하려면 아래 명령을 순서대로 실행하세요.

```bash
python3 -m vibe_quant show 1
python3 -m vibe_quant demo 1
python3 -m vibe_quant backtest --strategy 1 --data demo
```

`show`는 전략 규칙과 필수 데이터 항목, 토론 링크를 보여 줍니다. `demo`는 특정 거래일의 장 마감 시점에 가상 종목 180개를 대상으로 종목을 선별합니다. `backtest`는 가상 종목 30개의 시세로 선택한 기간의 성과를 계산합니다. 모의 데이터에서는 평일 780일(월요일~금요일)을 거래일로 가정합니다. 두 표본은 별도로 생성하므로 종목 코드가 같아도 두 실험의 보유 내역이 이어지지는 않습니다.

## 전략 실험

[공개 전략 41개](strategies/README.md)는 가격과 거래량, 소형주, 배당, 저변동성과 위험 관리, 저평가, 멀티팩터, 우량 성장주의 일곱 가지 유형으로 나뉩니다. 각 전략 카드에는 투자 대상 종목군, 필터, 순위 산정 방식, 편입 비중, 리밸런싱 조건과 함께 실행 명령과 토론 링크가 들어 있습니다.

| 연구 질문 | 실험할 전략 | 커뮤니티 연구 |
|---|---|---|
| 기존 보유 종목에 따라 선정 결과가 어떻게 달라질까요? | [VQ01 소형주 이동평균 회귀](strategies/VQ01.md) | [보유 종목 유지 기준](https://www.vibe-quant.com/community/?post=53) |
| 리밸런싱을 더 자주 하면 비용이 얼마나 늘어날까요? | [VQ03 월간 고배당 저변동성 전략](strategies/VQ03.md) | [배당과 변동성](https://www.vibe-quant.com/community/?post=51) |
| 이익수익률과 장부가치 대 시장가치 비율로 각각 매긴 순위를 어떻게 합칠까요? | [VQ06 가치주 EP + BP](strategies/VQ06.md) | [가치주 포트폴리오](https://www.vibe-quant.com/community/?post=48) |

![전략 목록에서 확인할 수 있는 종목 선정 조건, 필요 데이터, 연구 기간 및 토론 링크](assets/library_ko.png)

### VQ01 · 5위 종목을 계속 보유하는 이유

macOS나 Linux 터미널에서 하루치 표본을 저장한 뒤 5위 종목을 이미 보유한 상태로 다시 실행합니다. Windows에서는 에이전트에게 첫 번째 Python 명령의 출력을 UTF-8로 저장해 달라고 요청하세요. 기존 파일을 덮어쓰지 않도록 먼저 `local/case.json`이 없는지 확인하세요.

```bash
mkdir -p local
python3 -m vibe_quant demo 1 --rows > local/case.json
python3 -m vibe_quant run 1 --input local/case.json --held 990005
```

180개 종목 중 177개가 첫 번째 필터를 통과합니다. 이 가운데 유통 시가총액이 가장 작은 8개 종목을 뽑아 20일 이동평균선 대비 이격률이 낮은 순서로 정렬합니다. 보유 종목이 없으면 4위인 `990002`가 편입됩니다. 그런데 5위인 `990005`를 이미 보유하고 있다면 순위가 8위 이내이므로 계속 보유할 수 있습니다. 이 종목이 4자리 중 한 자리를 차지하므로 `990002`가 빠집니다. `selected`에서 `rank`와 `retained`를 확인해 보세요.

### VQ03 · 매주 리밸런싱하면 비용이 얼마나 늘어날까요?

**전략 설계**에서 **JSON 불러오기**를 눌러 [월간 설정](examples/vq03-monthly.json)과 [주간 설정](examples/vq03-weekly.json)을 하나씩 불러옵니다. 파일을 불러올 때마다 **백테스트 실행**을 누르세요. 아래 두 명령으로도 실행할 수 있습니다. 두 설정에서 다른 항목은 `frequency`뿐입니다.

```bash
python3 -m vibe_quant backtest --config examples/vq03-monthly.json
python3 -m vibe_quant backtest --config examples/vq03-weekly.json
```

| 가상 데이터 실험 기간 | 리밸런싱 주기 | 리밸런싱 판단 횟수 | 모의 체결 건수 | 총비용(위안) |
|---|---|---:|---:|---:|
| 2022-01-03 ~ 2022-12-28 | 매월 | 12 | 18 | 102.26 |
| 2022-01-03 ~ 2022-12-28 | 매주 | 52 | 36 | 214.27 |

이 실험에서는 매주 리밸런싱했을 때 비용이 **112.01위안** 더 들었습니다. 리밸런싱 날짜가 되어도 기존 종목을 그대로 보유할 수 있고, 하루에 여러 건의 거래가 체결될 수도 있습니다. 두 보고서에서 보유 종목이 처음 달라진 날짜를 찾아 그 전후의 거래 비용을 비교해 보세요. [추가 실험](docs/lab.md) · [영상 연계 실습](videos/README.md)

## 과거 데이터

내장된 가상 데이터로 모든 전략을 오프라인에서 실행할 수 있습니다. 실제 시세를 사용할 때는 전략 카드에 명시된 대상 종목군, 기간과 필수 항목을 먼저 확인하고 **데이터** 화면에서 정제 보고서를 검토하세요.

| 데이터 종류 | 용도 | 확인할 점 |
|---|---|---|
| 가상 데이터 | 전략 41개를 모두 오프라인으로 실행 | 종목과 시세는 모두 가상으로 생성한 예제입니다 |
| [A-Stock-Data](https://github.com/simonlin1212/a-stock-data) 공개 일봉 | 한 번에 상하이·선전 A주 1–20개 종목의 120–640거래일 데이터 요청 | 실제 기간은 더 짧을 수 있으며 과거 특별관리(ST) 지정 여부, 시가총액, 재무 데이터가 누락될 수 있습니다 |
| [로컬 CSV](docs/history_ko.md) | 종목 코드와 날짜를 기준으로 병합하고 과거 데이터와 사용자 정의 팩터 추가 | 신호 발생 당시 알 수 있었던 값만 사용하세요. 오늘의 값으로 과거 결측치를 채우면 안 됩니다 |
| [특정일 종목 선별](docs/data_ko.md) | `fetch`로 전략 15개의 필수 항목을 바로 조회할 수 있습니다. 나머지 26개는 추가 항목이 필요합니다 | 하루치 자료가 모두 있어도 전체 기간의 자료가 부족할 수 있습니다 |

**시세를 받으려면 인터넷 연결이 필요합니다.** 선택한 종목 코드는 공개 시세 제공처로 전송됩니다. 예제의 종목 코드는 테스트용입니다. 저장소에는 데이터를 내려받고 정제하는 도구가 포함되어 있습니다. 실제 시세는 사용자 컴퓨터에서 직접 받습니다. 데이터와 저장한 전략의 기본 경로는 `~/.vibe-quant`입니다.

```bash
python3 -m vibe_quant data list
python3 -m vibe_quant data fetch --codes 600519,000001,600036 --count 360
```

`DATASET_ID`를 응답에 표시된 `dataset.id`로 바꾸세요. [가격·거래량 예제](examples/price-volume.json)는 ST 필터를 꺼 둔 설정입니다. ST 종목을 제외하려면 먼저 거래일별 지정 여부를 채우고 필터를 켜세요. 내보낼 때는 기존 파일과 겹치지 않는 새 이름을 지정하세요.

```bash
python3 -m vibe_quant backtest --config examples/price-volume.json --data DATASET_ID
python3 -m vibe_quant data export --dataset DATASET_ID --out cleaned.csv
```

같은 결과를 다시 계산하려면 원본 데이터와 **설정 내보내기**로 저장한 JSON을 함께 보관하세요. 설정 파일에는 로컬 데이터 세트의 ID가 들어 있으며 시세 자체는 포함되지 않습니다. CSV로 개별 행을 검토할 수 있지만 전체 거래일 달력이 보존되지 않을 수 있습니다. [항목별 정의와 단위](docs/factors_ko.md) · [명령줄과 로컬 API](docs/api_ko.md)

## 결과 공유

**백테스트 보고서**에서 **토론용 요약 복사**를 누릅니다. 내용을 확인한 뒤 **커뮤니티 원문**을 여세요. VQ03이라면 “리밸런싱 여부를 52번 판단했는데 체결은 36건이었습니다. 보유 종목을 그대로 유지한 날은 언제인가요?”라고 질문할 수 있습니다. 실험 기간과 변경한 설정 한 가지, 차이를 확인한 날짜를 함께 적으세요.

[전략 커뮤니티](https://www.vibe-quant.com/community/)는 누구나 열람할 수 있습니다. 글이나 댓글을 쓰려면 로그인하세요. 프로그램이 자동으로 글을 올리거나 보유 내역을 전송하지 않습니다. 공유 전에 계좌 정보, 보유 내역, 로컬 경로와 데이터 세트 ID를 삭제하세요. [퀀트 입문](https://www.vibe-quant.com/learn/) · [거래 복기 실습](https://www.vibe-quant.com/agents/)

## 개발 참여

| 확인할 항목 | 소스 코드 |
|---|---|
| 데이터 수집 및 정제 | [과거 일봉](vibe_quant/history.py) · [가져오기와 내보내기](vibe_quant/data_io.py) |
| 전략과 팩터 | [전략 설정](vibe_quant/catalog.json) · [선별과 순위](vibe_quant/rules.py) · [지표 계산](vibe_quant/indicators.py) |
| 백테스트와 거래 기록 | [신호와 보고서](vibe_quant/backtest.py) · [체결과 비용](vibe_quant/execution.py) |
| 로컬 앱 | [웹 화면](vibe_quant/ui/) · [로컬 서버](vibe_quant/server.py) |

변경 사항을 제출하기 전에 저장소 최상위 디렉터리에서 [오프라인 테스트](tests/)를 실행하세요. 문제를 제보할 때는 가상 데이터로 재현할 수 있는 가장 간단한 절차를 적어 주세요. 자세한 내용은 [기여 가이드](CONTRIBUTING.md)를 참고하세요.

```bash
python3 -m unittest discover -s tests
```

## 변경 이력

버전별 변경 사항은 [CHANGELOG.md](CHANGELOG.md)에서 확인할 수 있습니다.

## 유의 사항

연구 및 모의 거래용 프로그램입니다. 증권사 계좌에 연결하거나 실제 주문을 실행하지 않으며 투자 자문을 제공하지 않습니다. 포트폴리오와 벤치마크 평가는 수정 전 주가를 사용합니다. 현금배당, 무상증자와 주식분할 등의 영향은 별도로 계산해야 합니다.

커뮤니티에서는 과거 데이터로 테스트한 전략 60개 중 연구·검증·홀드아웃 구간의 연환산 수익률이 모두 양수인 41개를 공개했습니다. 홀드아웃 구간도 선정에 사용했기 때문에 선택 편향이 발생하며 이 구간으로 독립적인 검증을 할 수 없습니다. 로컬 가상 예제는 규칙을 확인하기 위한 것입니다. 과거 성과와 모의 거래 결과가 미래 수익을 보장하지 않습니다.

## 라이선스

이 버전에는 자체 [Vibe-Quant 개인 비상업적 사용 라이선스 1.0](LICENSE)이 적용됩니다.

- **개인은 무료로 사용할 수 있습니다.** AI 에이전트로 학습하고 코드를 수정하거나 백테스트를 실행할 수 있습니다. 본인 자금의 투자 판단에도 사용할 수 있습니다. 본인 투자에서 수익이 발생했다는 사실만으로 상업적 사용으로 보지는 않습니다. 직접 작성한 연구 결과와 백테스트 요약은 무료로 공유할 수 있습니다.
- **별도 서면 허락 없이 상업적 사용은 금지됩니다.** 기업이나 기관의 내부 사용, 고객 자금 운용, 소프트웨어 재판매, 외부 서비스 제공과 매매 신호 판매는 허용되지 않습니다. 수정본에도 같은 제한이 적용됩니다.

복사, 포크 및 공유 조건은 [LICENSE](LICENSE)를 확인하세요. 다른 용도로 사용하려면 아래 이메일로 문의하세요.

**작성자:** Simon Lin · X [@linsizhen](https://x.com/linsizhen) · 이메일: [simonlin0423@gmail.com](mailto:simonlin0423@gmail.com)
