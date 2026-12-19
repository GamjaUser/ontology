# HIRA-Final – Render Free 배포 가이드

이 패키지는 기존 **HIRA-Final**의 세 가지 추천 방법(품명/속성/온톨로지), 웹 UI, 업로드 및 평가 기능을 유지하면서, **Render Free(512MB RAM)** 에 맞춰 준비한 웹 배포 전용 구성입니다. 실제 운영 중인 Render 계정·서비스를 변경하지 않습니다.

## 배포 버전의 차이

- `HIRA_SOURCE=local`만 사용하는 기본 배포 구성. **Fuseki 또는 Neo4j는 필요하지 않음.**
- 원본 `data/hira.ttl` (약 148 MB)은 GitHub의 일반 100 MB 파일 제한 초과. 포함된 `data/hira_index.pkl.gz` (약 11 MB)에 동일한 **24,424개 HIRA 항목의 검색 인덱스와 SKOS 분류 정보**를 미리 생성해 저장.
- 전체 RDF를 매 요청/시작 때 파싱하지 않으므로 메모리 절감. 인덱스는 **제공된 RDF에서 오프라인 생성한 신뢰된 파일**이며 사용자 업로드 파일을 역직렬화하지 않음.
- 기존의 Apache Jena Fuseki 6.2.0 JAR/시작 스크립트와 원본 TTL은 이 배포용 압축에 포함되지 않음. Fuseki를 테스트하려면 별도로 전달받은 원본 로컬 패키지 사용.
- **병원 테스트 데이터 및 정답 Excel은 배포 저장소에 포함하지 않음.** 공개 웹사이트에는 환자/기관 비공개 데이터 업로드를 피할 것.

## 1. GitHub 업로드

1. ZIP 해제 후 `HIRA-Final-Render` 폴더 안의 파일들(`app.py`, `render.yaml`, `requirements.txt`, `data/` 등)을 **새 GitHub 저장소 루트**에 업로드.
2. `data/hira_index.pkl.gz`가 약 11 MB로 GitHub에 올라갔는지 확인.
3. 예시 터미널 명령 (새 빈 저장소에 업로드할 경우):

```bash
git init
git add .
git commit -m "HIRA Final Render deploy"
git branch -M main
git remote add origin https://github.com/USERNAME/REPO.git
git push -u origin main
```

> 이미 `origin` 연결이 있다면 새로 추가하지 말 것. 데이터 접근 권한 확인 전까지 GitHub Private 권장.

## 2. Render Free 웹서버 만들기

1. https://dashboard.render.com 접속 → **New → Web Service**
2. 위 GitHub 저장소 연결 후 아래 입력.

| Render 설정 | 값 |
|---|---|
| Language/Runtime | Python 3 |
| Branch | main |
| Root Directory | 비움 (저장소 루트에 app.py가 있는 경우) |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `python app.py` |
| Instance Type | Free |
| Health Check Path | `/health` (선택) |
| Environment: HIRA_SOURCE | `local` |
| Environment: PYTHON_VERSION | `3.11.11` (또는 `.python-version`이 우선되지 않도록 확인) |

`render.yaml`도 포함됨. Render의 **Blueprints** 기능으로 생성할 경우 이 설정을 자동 적용할 수 있음. 이미 만든 다른 서비스(`db_final`)와 별도 서비스로 배포할 것을 권장.

## 3. 접속 및 테스트

- 배포 상태가 **Live**이면 Render가 발급한 `https://...onrender.com` URL 접속.
- `/health`: `{"status":"ok"}` 반환.
- **1장** → [엑셀(CSV) 데이터 업로드] → 로컬 PC의 `demo_input.csv` 또는 승인된 CSV/XLSX 업로드 → [Preprocessing] 클릭.
- **2장** → [첫 번째 품목 불러오기] → 품명/속성/온톨로지 중 선택 → [실행] 또는 [보험수가 매칭] 클릭.
- 3개 방식 모두 동일한 미리 생성된 HIRA 검색 인덱스를 사용하며, 정답 코드가 있는 CSV/XLSX의 경우 화면에서 Hit@1·Hit@3·MRR@3 산출.
- 업로드한 파일의 내용은 해당 브라우저 메모리에서 관리하고 Python 서버가 요청 단위로 처리. 서버 측 영구 DB·파일 저장 없음.

## 4. 기존 로컬 버전과 차이 및 제약

- 로컬에서 실행: `python -m pip install -r requirements.txt` 후 `python app.py` → http://127.0.0.1:8000. Python 3.11 권장.
- 무료 서버는 15분간 요청이 없으면 절전. 다시 접속 시 자동 재개되고 초기 로딩이 느릴 수 있음.
- **Render Free 512MB RAM / 0.1 CPU** 이므로 병원 데이터 300건 일괄 매칭, 다수 동시 접속은 느릴 수 있음. 메모리 이슈가 나타나면 Render 로그를 확인하고 더 큰 인스턴스 또는 별도 API/DB 구조 고려.
- 무료 서버 파일 시스템은 영구 저장소가 아님. 배포·재시작 시 파일 변경은 유지되지 않음. 단 `data/hira_index.pkl.gz`는 GitHub 배포 자산이므로 다시 배포됨.
- 이 웹사이트에는 로그인/접근 제한을 구현하지 않았으므로 **공개 URL을 아는 누구나 업로드·추천 API 이용 가능**. 병원 데이터 등 비공개 자료는 업로드하지 말고, 필요한 경우 인증 기능을 먼저 구현.
- 사용자가 선택하는 파일 업로드는 서버에 보관되지 않으며, 방문자가 바뀌어도 다른 방문자의 업로드 내용을 볼 수 없음. 영구 업로드 기록/성능 평가 저장이 필요하면 별도 저장소 구축 필요.

## 5. 배포 문제 확인

- Render 로그에 바인딩 오류가 나면 `PORT`와 `HOST=0.0.0.0` 확인. `python app.py`는 Render 환경에서 자동 사용.
- `data/hira_index.pkl.gz` 누락 시 추천 엔진이 실행되지 않음. GitHub에 커밋되었는지 확인.
- 502/503·OOM이면 512MB 제한과 동시 접속/일괄 매칭량을 점검.
- 브라우저 UI에서 일괄 300건 실행은 300개 HTTP 요청이 순차적으로 수행되는 구조로 시간이 걸릴 수 있음.

## 파일별 역할

- `app.py`: Python 웹서버, Excel/CSV 파싱 및 추천 API
- `vector_graph.py`: 세 가지 추천 알고리즘과 SKOS 분류 규칙
- `data/hira_index.pkl.gz`: 사전 생성된 HIRA 24,424품목·SKOS 인덱스
- `index.html`, `app.js`: 웹 UI 및 개별/일괄 매칭
- `render.yaml`: Render 서비스 설정
- `build_index_offline.py`: 원본 TTL을 교체했을 때 **로컬 고사양 PC**에서만 인덱스 다시 생성
