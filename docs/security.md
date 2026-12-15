# 구축 기록 및 검증 절차

## 1. 단일 창고 실습망

```mermaid
flowchart TD
  A["담당자 브라우저"] -->|"127.0.0.1:8080"| B["NGINX · ModSecurity CRS"]
  B -->|"proxy · TCP 8000"| C["Gunicorn · Django"]
  C -->|"data · TCP 5432"| D["PostgreSQL 16"]
  C -->|"커밋 뒤 JSONL"| E["audit 볼륨"]
  E -.->|"선택 연동"| F["Wazuh Agent → Manager"]
```

| 출발 | 목적지 | 허용 범위 | 구현 |
|---|---|---|---|
| 호스트 | edge | 루프백 TCP 8080 | 유일한 공개 포트 |
| edge | web | 업무상 TCP 8000 | proxy 네트워크 공유 |
| web | db | 업무상 TCP 5432 | data 네트워크 공유 |
| edge | db | 직접 연결 금지 | 공유 네트워크 없음 |
| 사내 단말 | web, db | 직접 접속 금지 | 호스트 포트 미게시 |

Compose 네트워크는 같은 망의 포트별·방향별 차단을 보장하지 않는다. 실망에서는 방화벽에 위 허용 흐름과 응답 트래픽만 등록하고 나머지는 기본 거부한다. 외부 접속 전 TLS를 구성하고 LOCAL_HTTP_LAB을 제거한다. 실습 DB 계정은 초기화 권한이 크므로 운영 시 마이그레이션 계정과 업무 계정을 분리한다. 업로드 파일은 비공개 볼륨에 두며 이 구성에서는 직접 제공하지 않는다.

## 2. 역할과 검수

관리자가 /admin/의 사용자 편집 화면에서 그룹을 부여한다. 그룹은 합산되며 일반 사용자에게 관리자 사이트 접근 권한이 필요하지 않다.

| 그룹 | 추가 권한 | 확인 방법 |
|---|---|---|
| 미지정 | 본인 상품과 입출고만 | 다른 사용자 상품은 404, CSV는 403 |
| WMS 창고책임자 | 전체 상품 운영 및 실사 조정 | 다른 담당자의 상품을 조정한 뒤 원장 확인 |
| WMS 반출승인자 | 기존 조회 범위 내 CSV 생성 | 이력에서 파일 저장 후 csv_generated 확인 |
| WMS 보안담당자 | /security/ 전체 이벤트 열람 | 업무 데이터 조회 범위는 그대로 유지 |

기본 역할에는 본인 상품 등록·변경이 포함된다. 보안 전용 읽기 계정과 건별 결재는 후속 과제다. 기존 staff의 그룹 전환 전 권한 목록을 보관한다. 관리 사이트 변경은 Django 관리자 기록도 함께 확인한다.

## 3. 5분 시연

1. 서로 다른 브라우저에서 demo와 슈퍼유저로 로그인한다. demo 계정으로 재고 1개를 출고하고 잔량과 원장 번호를 확인한다.
2. demo에서 /history/?export=csv 를 열어 403을 확인한다. 슈퍼유저 화면에서 /security/의 access_denied와 stock_out을 확인한다.
3. demo에 반출승인자 그룹을 부여하고 이력 화면을 새로고침한다. CSV를 생성한 뒤 동일 사용자 ID의 csv_generated를 확인한다. 파일 저장 완료 여부까지 추적하지는 않는다.
4. 격리된 데모에서 로그인 실패 이벤트 5개를 아래 명령으로 합성한다. 보안 화면을 새로고침하고 5분 뒤 경고가 사라지는지 확인한다. 전 계정 합계이므로 특정 계정에 대한 공격으로 단정하지 않는다.

```powershell
docker compose exec web python manage.py shell -c "from app.audit import record; [record('login_failed') for i in range(5)]"
docker compose exec web tail -n 10 /var/log/stockflow/events.jsonl
docker compose exec -e AUDIT_FILE= web python manage.py test
```

## 4. Wazuh 선택 연동

Linux 실습에서 web의 audit 볼륨을 호스트 전용 디렉터리 /var/log/stockflow에 바인드 마운트로 교체한다. UID 10001에 쓰기, 호스트 에이전트에 읽기만 허용한다. Docker Desktop의 이름 있는 볼륨은 호스트 경로와 다르다. 에이전트 ossec.conf의 ossec_config 안에 deploy/agent.xml 내용을 추가한다. 매니저에서 규칙 ID 중복을 확인하고 deploy/rules.xml을 /var/ossec/etc/rules/stockflow.xml로 배치한다. wazuh-logtest로 실제 JSON 한 줄을 입력해 110511(거부), 110512(CSV), 110513(인증 실패)을 확인하고 설정 검증 후 서비스를 재시작한다. 5분 집계는 Django에서 수행한다.

## 5. 테스트 및 장애 대응 기록

- 로컬 Python 3.12, Django 5.2.20, SQLite에서 16건 통과. 행 잠금이 필요한 마지막 재고 1개 동시 출고는 SQLite에서 건너뛴다. migrate, setup_roles 반복 실행, 정적 파일 수집, YAML 및 XML 구문 확인 완료.
- 원장 저장 오류 모의 시험에서 재고와 원장이 모두 이전 상태로 유지됐다. 실제 장애 시 해당 요청 UUID로 저장 여부를 확인하고 동일 입력으로만 재시도한다. 재고와 원장을 대조한 뒤 출고를 재개한다.
- [Actions 실행 기록](https://github.com/munjihwan020627/WMS/actions/runs/49482445364)에서 Docker Compose 기동, PostgreSQL 17개 테스트(동시 출고 포함), 그룹 생성과 WAF 경유 로그인 페이지 조회를 확인했다. Wazuh 실수집, WAF 차단 효과, 복구 시간은 별도 측정 대상이다.
- 로그 지연 시 DB 이벤트 번호와 파일의 event_id를 대조하고 디스크 잔량, 권한, 에이전트 상태를 점검한다. DB 저장 후 파일 쓰기가 실패하면 자동 재전송되지 않는다. 누락 범위를 별도 보존하고 재수집 후 대조한다. 운영 전 보관 기간과 로그 순환을 설정한다.
- 정상 요청이 WAF에서 거절되면 시각과 경로, 프록시 오류 기록을 확인한다. 테스트 환경에서 정상 요청을 재현해 필요한 경로와 규칙에 한정해 조정한 뒤 회귀 테스트한다.
- 변경 전 DB·media와 권한 목록을 백업하고 별도 환경에 복원해 상품 수량과 원장 건수를 비교한다. 장애 시 쓰기를 중단하고 기존 버전과 대응 백업을 함께 복원한다. 백업 이후 전표를 대조하고 승인 후 재개한다.
