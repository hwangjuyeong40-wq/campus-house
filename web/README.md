# 캠퍼스 하우스 — Flask 버전

Streamlit 버전과 **같은 Neon DB**를 쓰는 Flask 버전이에요. 화면과 서버만 새로 만들었고, SQL(`queries.py`)은 그대로예요.
가장 큰 차이는 **로그인 유지**예요. 쿠키와 `login_session` 테이블로 새로고침하거나 브라우저를 닫아도 7일 동안 로그인이 유지돼요.

## 파일 구조

| 파일 | 하는 일 |
|---|---|
| `app.py` | 주소별 처리 함수 (`/search`, `/broker/register` …). 서버의 중심 |
| `auth.py` | 로그인 유지: 토큰 발급, 쿠키 저장, 요청마다 회원 확인, 회원유형별 접근 제한 |
| `queries.py` | SQL 함수 (Streamlit 버전 복사 + 세션 함수 3개) |
| `db.py` | DB 연결·트랜잭션·오류 문구 (Streamlit 버전 복사, 접속 주소 읽는 부분만 변경) |
| `templates/` | HTML 화면 (`base.html`에 메뉴·디자인 공통) |
| `static/` | CSS, 글꼴(Pretendard), 예시 사진 |

## 내 컴퓨터에서 실행 (Windows)

```
cd C:\Users\why\Documents\GitHub\campus-house\web
python -m pip install -r requirements.txt
python app.py
```

브라우저에서 http://127.0.0.1:5000 을 열어요. 접속 주소는 `../.streamlit/secrets.toml`에서 자동으로 읽어요.

## Render 배포 설정

| 칸 | 값 |
|---|---|
| Root Directory | `web` |
| Build Command | `pip install -r requirements.txt` |
| Start Command | `gunicorn app:app` |
| 환경 변수 `DATABASE_URL` | Neon 접속 주소 (GitHub에 올리지 않음) |
| 환경 변수 `SECRET_KEY` | 긴 무작위 문자열 |

DB에는 `sql/login_session.sql`을 먼저 한 번 실행해야 해요.
