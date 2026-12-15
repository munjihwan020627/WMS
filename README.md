# StockFlow · 제조사 창고 보안 실습

가상 전자부품 제조사의 단일 창고를 가정합니다. **현장 직원의 정상 출고는 유지하면서 재고 조정과 CSV 반출을 분리**하고, 보안담당자가 변경·거부 내역을 확인할 수 있게 했습니다.

[구축 및 장애 대응](docs/security.md) · [고객 제안 발표 원고](docs/proposal.md) · [보안 테스트](app/test_security.py) · [동시 출고 테스트](app/test_concurrency.py)

> 기존 계정 정책 변경 · is_staff만으로 전체 재고를 관리할 수 없습니다. CSV 다운로드도 별도 승인 대상입니다. 기존 DB를 백업한 뒤 migrate, setup_roles를 실행하고 필요한 그룹을 부여하세요. 슈퍼유저는 모든 권한을 가집니다.

## 빠른 시작 · Docker Desktop (PowerShell)

저장소에서 아래 명령을 실행합니다. 기존 .env가 있으면 덮어쓰지 않습니다. DJANGO_SECRET_KEY와 POSTGRES_PASSWORD를 확인하세요.

```powershell
git switch feature/wms-security-lab
python deploy/init_env.py
docker compose up --build -d --wait
docker compose exec web python manage.py setup_roles
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo --username demo --password "Replace-With-Local-Test-Password"
```

[시연 화면](http://127.0.0.1:8080/) · [계정 관리](http://127.0.0.1:8080/admin/) · [보안 이벤트](http://127.0.0.1:8080/security/)

데모 전용 암호를 사용하세요. Docker 실습은 별도 PostgreSQL 볼륨에서 시작하며 기존 SQLite 데이터를 자동 이관하지 않습니다. 종료는 `docker compose down`으로 합니다.

## 로컬 Django 실행과 기존 기능

[GitHub Actions 검증 기록](https://github.com/munjihwan020627/WMS/actions/runs/49482445364) · PostgreSQL 17건 통과, SQLite 16건 통과 및 행 잠금 시험 1건 제외.

Django로 만든 상품 관리 실습을 **입고 → 출고 → 재고 확인 → 이력 추적**이 가능한 포트폴리오 프로젝트로 개선했습니다. 기존 IT 주변기기 샘플 데이터는 그대로 사용할 수 있습니다.

실제 고객 도입 사례나 상용 WMS가 아닌 학습·시연용 프로젝트입니다. 처리 시간 단축률, 재고 정확도 개선 등 실측하지 않은 성과는 기재하지 않습니다.

## 개선 내용

| 기존 구현 | 개선 구현 | 해결하려는 문제 |
|---|---|---|
| 상품 수량 직접 입력 | 입출고 서비스와 변경 원장 | 수량이 바뀐 이유 추적 |
| 비로그인 상품 변경 가능 | 로그인 필수·사용자별 소유권 검증 | 다른 사용자 데이터 접근 |
| 수량 음수 입력 가능 | 입력 검증·조건부 UPDATE·DB 제약 | 재고 부족 시 초과 출고 |
| 중복 제출 방어 없음 | 요청 UUID 고유 제약 및 동일 요청 재사용 | 새로고침·재전송 시 중복 처리 |
| 상품 실제 삭제 | 재고 0일 때 보관 종료 | 과거 입출고 내역 손실 |
| 기본 목록 화면 | 대시보드·안전재고·검색·페이지·CSV | 부족 상품 확인과 이력 검토 |
| 중복 add_product 함수 | 입력 폼·뷰·업무 서비스 분리 | 업무 규칙 중복 및 유지보수 |
| 실행 안내·테스트 없음 | 데모 생성 명령·업무 테스트·CI | 재현 가능한 시연 |

## 실행 (Python 3.12, PowerShell)

```powershell
git clone https://github.com/munjihwan020627/WMS.git
cd WMS
git checkout feature/wms-security-lab
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py setup_roles
.\.venv\Scripts\python.exe manage.py seed_demo --username demo --password "Choose-Your-Demo-Password"
.\.venv\Scripts\python.exe manage.py runserver
```

http://127.0.0.1:8000 에서 위 계정으로 로그인합니다. 데모 명령은 상품 6개, 입출고 12건을 생성하며 기존 계정을 덮어쓰지 않습니다. 상품 신규 등록 시 재고는 0이며 입고 화면에서 수량을 추가합니다.

ZIP 개선본을 받은 경우 압축을 풀고 WMS 폴더에서 시작합니다. 위 git clone, cd, git checkout 단계는 건너뜁니다.

관리자 기능은 별도로 생성한 계정으로 확인합니다.

```powershell
.\.venv\Scripts\python.exe manage.py createsuperuser
```

일반 사용자는 본인 상품만 조회·등록·수정·입출고할 수 있습니다. 전체 상품 운영과 실사 조정은 각각 별도 권한이 필요합니다. 실사 조정 수량은 실측 총수량이 아닌 **증감량**입니다. 전산 10개·실측 8개라면 -2를 입력합니다.

## 3분 시연

1. 데모 계정 로그인 → 대시보드에서 안전재고 이하 상품 확인.
2. 랜 케이블 검색 → 입고 10개·사유 '거래처 납품'·전표 'IN-001' 저장.
3. 동일 상품 출고 3개 → 변경 후 수량과 담당자·사유 확인.
4. 잔여 재고보다 큰 출고 요청 → 오류 표시, 수량과 이력 유지 확인.
5. 반출 권한 부여 후 이력에서 출고 필터 → CSV 다운로드.
6. 창고책임자 계정으로 실사 조정 → 음수 증감량 처리와 이력 확인.

## 설계

```mermaid
flowchart TD
    A["로그인 사용자"] --> B["Django 뷰·폼 검증"]
    B --> C["상품 소유권 확인"]
    C --> D["입출고 서비스"]
    D --> E["트랜잭션"]
    E --> F["조건부 재고 UPDATE"]
    F --> G["입출고 원장 INSERT"]
```

- Product: 소유 사용자, 상품명, 보관 위치, 현재고, 단가, 안전재고 기준, 활성 상태.
- StockMovement: 상품, 담당자, 유형, 증감량, 처리 후 수량, 사유, 전표, 요청 UUID, 시각.
- 입출고 원장은 웹/관리자 화면에서 수정·삭제할 수 없습니다. 잘못된 처리는 사유를 남긴 반대 입출고 또는 관리자 조정으로 보정합니다.
- 서비스에서 DB 트랜잭션으로 재고 갱신과 원장 작성을 묶습니다. 원장 저장에 실패하면 재고도 롤백합니다.
- SQL 조건에 현재고 하한을 포함하고 F 표현식으로 수량을 갱신합니다. DB CheckConstraint도 음수 재고를 방지합니다.
- 요청 UUID를 재사용한 동일 요청은 기존 결과를 반환합니다. 다른 내용으로 재사용하면 거부합니다.
- 보관 위치는 단일 창고 내 문자열입니다. 다중 창고·로케이션별 재고·바코드·LOT·예약 재고·주문 자동 차감·ERP 연동은 구현 범위에 포함하지 않습니다.
- 기존 Order 모델은 데이터 호환용으로 보존했으며 주문 처리 기능은 제공하지 않습니다.

## 기존 데이터 업그레이드

기존 DB와 media 폴더는 먼저 백업합니다. 저장소의 예전 db.sqlite3는 개선 브랜치에서 추적 대상에서 제외하여 새로 설치할 때 빈 DB에서 시작합니다. 이미 가지고 있는 로컬 DB는 삭제하지 말고 migrate를 실행합니다.

기존 상품은 owner가 비어 있어 일반 사용자에게 노출되지 않습니다. 관리자가 /admin/에서 실제 소유자를 지정해야 합니다. 기존 수량은 유지되며 과거에 없었던 입출고 이력을 만들어내지 않습니다. 따라서 기존 상품의 원장은 **업그레이드 시점 이후의 증감만** 설명합니다. 음수 재고·단가가 발견되면 마이그레이션을 중단하므로 백업 후 원인을 확인해 정정해야 합니다.

## 검증

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```


SQLite는 로컬 시연용입니다. select_for_update의 행 잠금은 SQLite에서 적용되지 않으며 동시 쓰기 시 잠금 오류가 발생할 수 있습니다. 조건부 UPDATE와 트랜잭션으로 잘못된 재고 확정을 방지하지만 동시 요청의 원활한 재시도까지 보장하지 않습니다. 다중 작업자 운영 단계에서는 PostgreSQL 전환과 동시성 통합 테스트가 필요합니다.

배포 시 DJANGO_DEBUG=false, DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS를 환경변수로 설정해야 합니다. .env 자동 로딩은 하지 않습니다. HTTPS·정적 파일 서빙·업로드 격리·백업·운영 DB 설정은 별도 배포 작업입니다.

## 포트폴리오 작성 예시

> 소규모 판매자의 입출고 추적 문제를 가정하여 Django 기반 재고 관리 시스템을 개선했습니다. 상품 수량을 직접 수정하던 구조를 입출고 원장 중심으로 바꾸고, 재고 갱신과 이력 저장을 하나의 트랜잭션으로 처리했습니다. 사용자별 접근 제어, 음수 재고 방지, 중복 요청 처리, 안전재고 대시보드와 CSV 내보내기를 구현했습니다.

위 설명은 구현 범위 설명이며 운영 성과를 의미하지 않습니다. 새 기능의 설계와 코드를 직접 검토하고 시연한 뒤 본인이 이해·설명할 수 있는 부분을 중심으로 기재하세요.

