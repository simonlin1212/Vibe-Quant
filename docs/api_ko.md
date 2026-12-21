[简体中文](api.md) · [English](api_en.md) · **한국어**

# Vibe-Quant V1.4 로컬 API

저장소 최상위 폴더에서 Python 3.9 이상으로 명령을 실행하세요.

```bash
python3 -m vibe_quant ui
python3 -m vibe_quant ui --port 8766 --no-browser
python3 -m vibe_quant backtest --strategy 12 --data demo
python3 -m vibe_quant backtest --config exported-strategy.json
python3 -m vibe_quant backtest --config strategy.json --data quotes.csv
```

기본 주소는 `http://127.0.0.1:8765/`입니다. `--strategy`와 `--config` 중 하나만 사용하세요. 전략 번호는 1부터 42까지이며 `--data`에 `demo`, 로컬 데이터 세트 ID 또는 UTF-8 CSV 경로를 지정하세요. 화면에서 내보낸 파일에는 `dataset`과 `config`가 모두 들어 있습니다. 설정값만 있는 파일에는 `--data`가 필요합니다. 내보낸 설정으로 데이터 세트를 바꿔 실행하려면 기간을 확인하고 설정값만 담은 파일과 새 `--data` 값을 사용하세요. `backtest --data demo`로 기본 전략 1을 실행할 수 있습니다.

## 명령줄에서 과거 데이터 관리하기

| 명령 | 용도 |
| --- | --- |
| `python3 -m vibe_quant data list` | 가상 예제와 로컬 데이터 세트의 요약을 확인합니다. |
| `python3 -m vibe_quant data fetch --codes 600519,000001 --count 360` | 지정 종목의 공개 일봉을 조회하고 정제해 로컬에 저장합니다. `--previous ID`로 기존 버전과 대조한 후 이어 붙일 수 있습니다. |
| `python3 -m vibe_quant data import --file quotes.csv` | 로컬 UTF-8 CSV를 가져옵니다. `--previous ID`로 종목 코드와 거래일에 맞춰 기존 데이터를 보완할 수 있습니다. |
| `python3 -m vibe_quant data export --dataset ID --out clean.csv` | 일봉과 사용 가능한 팩터를 새 CSV에 저장합니다. 예시 데이터를 확인하려면 `demo`를 사용하세요. |

`ID`를 `data list`에서 얻은 식별자로 바꾸세요. 조회, 가져오기, 내보내기는 `id`와 `report`가 들어 있는 `dataset` 요약을 반환합니다. 조회와 가져오기는 새 버전을 저장하므로 이전 ID로 결과를 재현할 수 있습니다. 가져오기와 내보내기는 로컬 파일만 사용합니다. 내보낼 때는 아직 존재하지 않는 파일 경로를 지정하세요.

화면과 명령줄은 같은 열 이름을 사용하며 BOM이 포함된 UTF-8 CSV를 내보냅니다. 여섯 자리를 보존하려면 스프레드시트에서 `code`를 텍스트로 불러오세요. 수식처럼 보이는 문자열에는 텍스트 표시 문자가 붙고 결측값은 빈칸으로 남습니다. 실제 시세 행은 다시 가져올 수 있고 추정 상장 거래일 수는 가져올 때 다시 계산됩니다. 로컬 데이터 세트에 전체 거래일 달력과 출처가 보존되므로 정확한 재현에는 원래 ID를 사용하세요. `demo` CSV는 `99`로 시작하는 가상 종목만 담고 있어 예제 시세와 팩터를 대조할 때 사용합니다.

## 로컬 HTTP API

| 요청 | 입력 | 성공 결과 |
| --- | --- | --- |
| `GET /api/state?dataset=demo` | 쿼리 `dataset`, 기본값 `demo` | 제품명과 버전, 데이터 세트 요약, 활성 데이터, 저장한 전략, 팩터, 업종 이름과 템플릿 |
| `GET /api/demo?strategy=1` | 내장 `strategy` 번호 1~42 | 하루치 가상 선별 결과. `source`는 `synthetic` |
| `GET /api/data.csv?dataset=demo` | 쿼리 `dataset`에 `demo` 또는 로컬 ID | 일봉과 사용 가능한 팩터를 담은 UTF-8 CSV |
| `POST /api/fetch` | 여섯 자리 주식 또는 ETF 코드 배열 `codes`, 거래일 수 `count` 120~640일(기본 360일, 모두 ETF이면 최대 3,200일), 선택 사항인 이전 데이터 세트 ID `previous` | `dataset` 요약 |
| `POST /api/import` | CSV 본문 `text`, 이름 `name`, 선택 사항인 이전 ID `previous` | `dataset` 요약 |
| `POST /api/strategy` | 이름 `name`, 설정 객체 `config`, 선택 사항인 `dataset` ID | `id`, `name`, `config`와 함께 저장한 데이터 세트 ID가 포함된 `strategy` |
| `POST /api/backtest` | `dataset` ID와 설정 객체 `config` | 명령줄과 같은 백테스트 결과 |

`config`에는 `frequency`, `sizing`, `retry_sells`, `industries` 등을 선택해 넣을 수 있습니다. 값은 [백테스트 기준](backtest_ko.md)을 참고하세요. `/api/state`의 `industries`는 현재 데이터 세트에 나온 업종 이름 목록이며 업종 자료가 없으면 빈 목록입니다.

데이터 세트 요약에는 출처, 시작일과 종료일, 행 수, 종목 코드와 정제 보고서가 포함됩니다. 갱신할 때 새 ID를 발급하므로 이전 버전도 재현할 수 있습니다. 데이터와 전략은 기본적으로 `~/.vibe-quant`에 저장합니다. `VIBE_QUANT_HOME`으로 소스 트리 밖의 다른 폴더를 지정할 수 있습니다.

Host는 로컬 서비스 포트와 일치해야 합니다. 브라우저에서는 동일 출처로 요청하고 로컬 명령줄에서는 Origin을 생략할 수 있습니다. 쓰기 요청은 `application/json`으로 최대 8 MiB까지 허용됩니다. 이름은 최대 80자입니다. 실패 응답에는 `ok: false`와 중국어 `error` 메시지가, 성공한 JSON 응답에는 `ok: true`가 포함됩니다. 사용자가 요청할 때만 시세를 내려받으며 CSV, 전략과 백테스트 결과는 로컬에 보관합니다.
