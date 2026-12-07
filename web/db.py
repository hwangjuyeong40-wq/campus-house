"""
db.py : 캠퍼스 하우스의 DB 접근은 모두 이 파일을 거친다.

수업 실습 코드의 흐름(연결 → 커서 → execute(%s) → commit → 닫기)을
함수 다섯 개로 묶어 두고, 화면 파일에서는 이 함수만 부른다.

[Flask 버전] Streamlit 버전의 db.py를 그대로 복사했고, 접속 주소를 읽는 부분(database_url)만 바꿨다.
  Streamlit: st.secrets["database"]["url"]   (secrets.toml)
  Flask    : 환경 변수 DATABASE_URL         (Render의 Environment 설정)
  내 컴퓨터에서는 환경 변수가 없으면 Streamlit 버전의 .streamlit/secrets.toml을 대신 읽는다.
  (그 파일은 이미 .gitignore에 들어 있어서 GitHub에 올라가지 않는다)

    fetch_all(sql, params)   SELECT 결과 여러 행
    fetch_one(sql, params)   SELECT 결과 한 행
    execute(sql, params)     INSERT/UPDATE/DELETE 한 문장 + COMMIT
    transaction()            여러 문장을 한 트랜잭션으로 (with 블록)
    friendly_error(e)        DB 오류 → 화면에 보여줄 한국어 문장
"""
import os
from contextlib import contextmanager
from pathlib import Path

import psycopg2
from psycopg2.extras import RealDictCursor


# 제약조건 이름 → 화면에 보여줄 문장 (4단계 무결성 제약조건 정의서의 이름과 같다)
ERROR_MESSAGES = {
    "pk_member": "이미 사용 중인 아이디입니다.",
    "uq_member_email": "이미 가입된 이메일입니다.",
    "chk_member_phone": "연락처는 010-0000-0000 형식으로 입력해 주세요.",
    "pk_broker": "이미 등록된 중개등록번호입니다.",
    "chk_property_amount": "금액과 면적은 0 이상이어야 합니다.",
    "chk_property_zip": "우편번호는 숫자 5자리입니다.",
    "chk_option_name": "선택할 수 없는 옵션입니다.",
    "chk_inquiry_visit": "방문희망일은 문의한 날 이후로 골라 주세요.",
    "chk_contract_period": "계약종료일은 계약시작일보다 뒤여야 합니다.",
    "chk_review_rating": "평점은 1~5점입니다.",
    "uq_review_member_property": "이 매물에는 이미 리뷰를 작성했습니다.",
    "chk_property_status": "거래상태는 '등록' 또는 '계약완료'만 됩니다.",
}
DEFAULT_ERROR = "처리 중 문제가 생겼습니다. 잠시 후 다시 시도해 주세요."

# 내 컴퓨터에서 실행할 때 쓰는 비밀 파일 (web/의 한 단계 위 폴더에 있는 Streamlit 설정)
LOCAL_SECRETS = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"


def database_url():
    """접속 주소: 환경 변수(Render) → 없으면 secrets.toml(내 컴퓨터)."""
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    if LOCAL_SECRETS.exists():
        import tomllib   # 내 컴퓨터에서만 쓰므로 필요할 때 불러온다
        with open(LOCAL_SECRETS, "rb") as f:
            return tomllib.load(f)["database"]["url"]
    raise RuntimeError("DATABASE_URL 환경 변수가 없습니다. Render의 Environment에 넣어 주세요.")


def get_connection():
    """환경 변수 DATABASE_URL의 주소로 Neon에 연결한다.

    연결을 계속 띄워 두지 않고 요청마다 새로 연다.
    Neon 무료 서버는 쉬는 동안 연결을 끊기 때문에, 띄워 둔 연결을 쓰면 오류가 나기 쉽다.
    RealDictCursor를 쓰면 결과가 row["name"]처럼 컬럼 이름으로 꺼낼 수 있는 형태로 나온다.
    """
    return psycopg2.connect(database_url(), cursor_factory=RealDictCursor)


def fetch_all(sql, params=None):
    """SELECT 결과를 여러 행(딕셔너리 목록)으로 돌려준다."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        conn.close()


def fetch_one(sql, params=None):
    """SELECT 결과 한 행을 돌려준다. 결과가 없으면 None."""
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()
    finally:
        conn.close()


def execute(sql, params=None):
    """INSERT·UPDATE·DELETE 한 문장을 실행하고 COMMIT한다.

    RETURNING이 있으면 돌려받은 한 행을, 없으면 바뀐 행 수를 돌려준다.
    `with conn:` 블록은 성공하면 COMMIT, 오류가 나면 ROLLBACK을 자동으로 해 준다.
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                cur.execute(sql, params)
                if cur.description is not None:   # RETURNING 결과가 있을 때
                    return cur.fetchone()
                return cur.rowcount
    finally:
        conn.close()


@contextmanager
def transaction():
    """여러 문장을 한 트랜잭션으로 묶는다.

    사용법:
        with transaction() as cur:
            cur.execute("INSERT ... RETURNING property_id", (...))
            new_id = cur.fetchone()["property_id"]
            cur.execute("INSERT INTO property_option ...", (new_id, ...))

    블록 안의 문장이 모두 성공하면 COMMIT, 하나라도 오류가 나면 전부 ROLLBACK된다.
    """
    conn = get_connection()
    try:
        with conn:
            with conn.cursor() as cur:
                yield cur
    finally:
        conn.close()


def friendly_error(e):
    """DB 오류를 화면용 한국어 문장으로 바꾼다.

    제약조건에 걸린 오류에는 PostgreSQL이 제약조건 이름을 담아 보내므로(e.diag.constraint_name),
    그 이름으로 ERROR_MESSAGES에서 문장을 찾는다.
    """
    diag = getattr(e, "diag", None)
    name = getattr(diag, "constraint_name", None)
    return ERROR_MESSAGES.get(name, DEFAULT_ERROR)

