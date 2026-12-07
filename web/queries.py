"""
queries.py : 기능별 SQL을 모아 둔 파일.

화면 파일에는 SQL을 쓰지 않고, 여기 있는 함수만 부른다.

[Flask 버전] Streamlit 버전의 queries.py를 그대로 복사했다. 화면과 상관없는 SQL이라 바꿀 것이 없다.
맨 아래에 로그인 유지용 세션 함수 3개만 새로 더했다.
SQL을 고칠 때 이 파일만 보면 되고, 보고서에 SQL을 정리할 때도 이 파일을 그대로 쓸 수 있다.
모든 값은 %s 자리표시자로 넘겨 SQL 인젝션을 막는다.
"""
from db import execute, fetch_all, fetch_one, transaction


# ---------------------------------------------------------------------
# 4.1 로그인
# ---------------------------------------------------------------------
def get_login_member(member_id):
    """로그인에 필요한 회원 정보를 가져온다.

    공인중개사면 중개등록번호도 함께 가져오도록 broker를 LEFT OUTER JOIN 한다.
    임차인은 broker에 짝이 없으므로 broker_reg_no가 NULL(None)로 나온다.
    """
    sql = """
        SELECT m.member_id, m.password_hash, m.name, m.member_type, b.broker_reg_no
        FROM member m
        LEFT OUTER JOIN broker b ON b.member_id = m.member_id
        WHERE m.member_id = %s
    """
    return fetch_one(sql, (member_id,))


# ---------------------------------------------------------------------
# 첫 화면 (로그인 전)
# ---------------------------------------------------------------------
def get_site_stats():
    """첫 화면에 보여줄 숫자: 지금 등록된 매물 수, 리뷰 수, 중개사무소 수."""
    sql = """
        SELECT (SELECT COUNT(*) FROM property WHERE deal_status = '등록') AS open_count,
               (SELECT COUNT(*) FROM review)                           AS review_count,
               (SELECT COUNT(*) FROM broker)                           AS broker_count
    """
    return fetch_one(sql)


# ---------------------------------------------------------------------
# 4.2 매물 검색 · 상세 (임차인)
# ---------------------------------------------------------------------
# 옵션 목록은 schema.sql의 chk_option_name과 같아야 한다.
# 화면에서는 이 목록 밖의 값을 고를 수 없게 하고(1차), DB의 CHECK가 한 번 더 막는다(2차).
OPTION_NAMES = ["세탁기", "에어컨", "냉장고", "전자레인지", "인덕션", "책상", "침대", "옷장"]


def get_price_limits():
    """검색 조건의 기본값(= 제한 없음)으로 쓸, 등록 매물의 최대 보증금·월세."""
    sql = """
        SELECT COALESCE(MAX(deposit), 0)      AS max_deposit,
               COALESCE(MAX(monthly_rent), 0) AS max_rent
        FROM property
        WHERE deal_status = '등록'
    """
    return fetch_one(sql)


def search_properties(max_deposit, max_rent, options):
    """조건에 맞는 '등록' 상태 매물과 리뷰 수·평균 평점.

    options가 비어 있으면 옵션 조건을 붙이지 않는다.
    옵션을 골랐으면 '고른 옵션을 모두 가진 매물'만 남긴다 (6장 디비전을 SQL로 쓴 것).
    """
    sql = """
        SELECT p.property_id, p.base_address, p.detail_address,
               p.deposit, p.monthly_rent, p.area, p.maintenance_fee, p.registered_date,
               (SELECT array_agg(o.option_name ORDER BY o.option_name)
                FROM property_option o
                WHERE o.property_id = p.property_id) AS options,
               COUNT(r.review_id)      AS review_count,
               ROUND(AVG(r.rating), 1) AS avg_rating
        FROM property p
        LEFT OUTER JOIN review r ON r.property_id = p.property_id
        WHERE p.deal_status = '등록'
          AND p.deposit      <= %s
          AND p.monthly_rent <= %s
    """
    params = [max_deposit, max_rent]

    if options:
        sql += """
          AND p.property_id IN (SELECT property_id
                                FROM property_option
                                WHERE option_name = ANY(%s)
                                GROUP BY property_id
                                HAVING COUNT(*) = %s)
        """
        params += [list(options), len(options)]

    sql += """
        GROUP BY p.property_id
        ORDER BY p.monthly_rent, p.property_id
    """
    return fetch_all(sql, params)


def get_property_detail(property_id):
    """매물 정보 + 중개사 상호·연락처 + 옵션 목록(파이썬 리스트로 받음)."""
    sql = """
        SELECT p.*, b.office_name, m.phone AS broker_phone,
               (SELECT array_agg(o.option_name ORDER BY o.option_name)
                FROM property_option o
                WHERE o.property_id = p.property_id) AS options
        FROM property p
        JOIN broker b ON b.broker_reg_no = p.broker_reg_no
        JOIN member m ON m.member_id = b.member_id
        WHERE p.property_id = %s
    """
    return fetch_one(sql, (property_id,))


def get_property_reviews(property_id):
    """매물에 달린 리뷰 (최신순). 작성자 이름은 화면에서 가려서 보여준다."""
    sql = """
        SELECT r.rating, r.review_text, r.created_date, m.name
        FROM review r
        JOIN member m ON m.member_id = r.member_id
        WHERE r.property_id = %s
        ORDER BY r.created_date DESC, r.review_id DESC
    """
    return fetch_all(sql, (property_id,))


# ---------------------------------------------------------------------
# 4.5 매물 등록 (공인중개사)
# ---------------------------------------------------------------------
def register_property(broker_reg_no, deposit, monthly_rent, area, maintenance_fee,
                      zip_code, base_address, detail_address, options):
    """매물과 옵션을 한 트랜잭션으로 저장하고 새 매물번호를 돌려준다.

    옵션 INSERT가 하나라도 실패하면 매물 INSERT까지 함께 취소된다.
    """
    with transaction() as cur:
        cur.execute(
            """
            INSERT INTO property (broker_reg_no, deposit, monthly_rent, area, maintenance_fee,
                                  zip_code, base_address, detail_address)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING property_id
            """,
            (broker_reg_no, deposit, monthly_rent, area, maintenance_fee,
             zip_code, base_address, detail_address),
        )
        new_id = cur.fetchone()["property_id"]

        for name in options:
            cur.execute(
                "INSERT INTO property_option (property_id, option_name) VALUES (%s, %s)",
                (new_id, name),
            )
    return new_id


# ---------------------------------------------------------------------
# 4.7 계약 등록 (공인중개사)
# ---------------------------------------------------------------------
def get_my_open_properties(broker_reg_no):
    """계약을 걸 수 있는 내 매물: 내가 등록했고 지금 '등록' 상태인 것."""
    sql = """
        SELECT property_id, base_address, detail_address, deposit, monthly_rent
        FROM property
        WHERE broker_reg_no = %s AND deal_status = '등록'
        ORDER BY property_id
    """
    return fetch_all(sql, (broker_reg_no,))


def get_inquirers(property_id):
    """이 매물에 문의한 임차인 목록 (계약 상대를 고를 때 참고용). 여러 번 문의해도 한 번만."""
    sql = """
        SELECT m.member_id, m.name, MAX(i.inquiry_date) AS last_inquiry
        FROM inquiry i
        JOIN member m ON m.member_id = i.member_id
        WHERE i.property_id = %s
        GROUP BY m.member_id, m.name
        ORDER BY last_inquiry DESC
    """
    return fetch_all(sql, (property_id,))


def get_member_type(member_id):
    """회원유형 확인. 없는 아이디면 None."""
    row = fetch_one("SELECT member_type FROM member WHERE member_id = %s", (member_id,))
    return row["member_type"] if row else None


class PropertyNotOpen(Exception):
    """계약하려는 매물이 내 매물이 아니거나 이미 계약완료인 경우"""


def register_contract(broker_reg_no, member_id, property_id, start_date, end_date):
    """계약 INSERT와 매물 거래상태 UPDATE를 한 트랜잭션으로 실행한다 (보완 25).

    둘 중 하나라도 실패하면 둘 다 취소된다.
    - 종료일이 시작일보다 앞이거나 같으면 INSERT가 chk_contract_period에 걸려 실패 → UPDATE도 안 됨 (E5)
    - UPDATE가 0행이면(내 매물이 아니거나 그 사이 이미 계약됨) 예외를 일으켜 INSERT까지 취소
    """
    with transaction() as cur:
        cur.execute(
            """
            INSERT INTO contract (member_id, property_id, start_date, end_date)
            VALUES (%s, %s, %s, %s)
            RETURNING contract_id
            """,
            (member_id, property_id, start_date, end_date),
        )
        contract_id = cur.fetchone()["contract_id"]

        cur.execute(
            """
            UPDATE property SET deal_status = '계약완료'
            WHERE property_id = %s AND broker_reg_no = %s AND deal_status = '등록'
            """,
            (property_id, broker_reg_no),
        )
        if cur.rowcount == 0:
            raise PropertyNotOpen()
    return contract_id


def get_my_contracts(broker_reg_no):
    """내 매물에 맺어진 계약 목록 (최근 계약 먼저)."""
    sql = """
        SELECT c.contract_id, c.property_id, p.base_address, p.detail_address,
               m.name, c.member_id, c.start_date, c.end_date
        FROM contract c
        JOIN property p ON p.property_id = c.property_id
        JOIN member   m ON m.member_id   = c.member_id
        WHERE p.broker_reg_no = %s
        ORDER BY c.contract_id DESC
    """
    return fetch_all(sql, (broker_reg_no,))


# ---------------------------------------------------------------------
# 4.3 내 리뷰 (임차인)
# ---------------------------------------------------------------------
def get_reviewable_properties(member_id):
    """리뷰를 쓸 수 있는 매물: 내가 계약했고, 입주일이 지났고, 아직 리뷰를 안 쓴 매물.

    - 같은 매물에 재계약을 여러 번 했어도 매물은 한 줄만 (GROUP BY)
    - 입주 전 계약은 제외: start_date <= CURRENT_DATE (12월 1일 결정)
    - 이미 쓴 매물은 제외: NOT EXISTS (리뷰는 한 사람이 매물당 하나)
    """
    sql = """
        SELECT p.property_id, p.base_address, p.detail_address,
               MIN(c.start_date) AS first_start, MAX(c.end_date) AS last_end
        FROM contract c
        JOIN property p ON p.property_id = c.property_id
        WHERE c.member_id = %s
          AND c.start_date <= CURRENT_DATE
          AND NOT EXISTS (SELECT 1 FROM review r
                          WHERE r.member_id = c.member_id
                            AND r.property_id = c.property_id)
        GROUP BY p.property_id, p.base_address, p.detail_address
        ORDER BY last_end DESC
    """
    return fetch_all(sql, (member_id,))


def has_moved_in(member_id, property_id):
    """리뷰 저장 직전 한 번 더 확인: 이 매물에 입주한(시작일이 지난) 계약이 있는가 (보완 13).

    화면에는 쓸 수 있는 매물만 보여주지만, 저장하는 순간에도 다시 확인한다.
    (화면이 열려 있는 사이 계약이 지워졌거나, 다른 경로로 요청이 들어와도 막기 위해)
    """
    sql = """
        SELECT 1 FROM contract
        WHERE member_id = %s AND property_id = %s AND start_date <= CURRENT_DATE
        LIMIT 1
    """
    return fetch_one(sql, (member_id, property_id)) is not None


def add_review(member_id, property_id, rating, review_text):
    """리뷰 저장. 같은 매물에 두 번 쓰면 uq_review_member_property, 평점이 1~5가 아니면 chk_review_rating."""
    sql = """
        INSERT INTO review (member_id, property_id, rating, review_text)
        VALUES (%s, %s, %s, %s)
        RETURNING review_id
    """
    return execute(sql, (member_id, property_id, rating, review_text))["review_id"]


def get_my_reviews(member_id):
    """내가 쓴 리뷰 목록 (최근 것 먼저)."""
    sql = """
        SELECT r.review_id, r.property_id, p.base_address, p.detail_address,
               r.rating, r.review_text, r.created_date
        FROM review r
        JOIN property p ON p.property_id = r.property_id
        WHERE r.member_id = %s
        ORDER BY r.created_date DESC, r.review_id DESC
    """
    return fetch_all(sql, (member_id,))


def delete_my_review(review_id, member_id):
    """내 리뷰 삭제. 지워진 행 수를 돌려준다 (0이면 내 리뷰가 아니거나 이미 지워진 것).

    WHERE에 member_id를 함께 거는 이유: 리뷰번호만으로 지우면,
    번호를 바꿔 보내는 것만으로 남의 리뷰를 지울 수 있기 때문.
    """
    sql = "DELETE FROM review WHERE review_id = %s AND member_id = %s"
    return execute(sql, (review_id, member_id))


# ---------------------------------------------------------------------
# 4.1 회원가입
# ---------------------------------------------------------------------
def signup_member(member_id, password_hash, name, phone, email, member_type,
                  broker_reg_no=None, office_name=None, office_location=None):
    """회원가입. 공인중개사는 member + broker 두 테이블에 넣으므로 한 트랜잭션으로 묶는다.

    - 아이디 중복 → pk_member, 이메일 중복 → uq_member_email (E1), 연락처 형식 → chk_member_phone
    - 중개등록번호 중복 → pk_broker. 이때 앞의 member INSERT까지 함께 취소된다.
    """
    with transaction() as cur:
        cur.execute(
            """
            INSERT INTO member (member_id, password_hash, name, phone, email, member_type)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (member_id, password_hash, name, phone, email, member_type),
        )
        if member_type == "공인중개사":
            cur.execute(
                """
                INSERT INTO broker (broker_reg_no, member_id, office_name, office_location)
                VALUES (%s, %s, %s, %s)
                """,
                (broker_reg_no, member_id, office_name, office_location),
            )


# ---------------------------------------------------------------------
# 4.2 상담 문의 (임차인)
# ---------------------------------------------------------------------
def add_inquiry(member_id, property_id, content, visit_date):
    """상담 문의 저장. visit_date가 None이면 NULL로 저장된다 (방문 없이 상담만).

    문의일(inquiry_date)은 DB가 오늘 날짜로 채운다 (DEFAULT CURRENT_DATE).
    방문희망일이 문의일보다 앞이면 chk_inquiry_visit에 걸린다.
    """
    sql = """
        INSERT INTO inquiry (member_id, property_id, content, visit_date)
        VALUES (%s, %s, %s, %s)
        RETURNING inquiry_id
    """
    return execute(sql, (member_id, property_id, content, visit_date))["inquiry_id"]


# ---------------------------------------------------------------------
# 4.6 들어온 문의 (공인중개사)
# ---------------------------------------------------------------------
def get_broker_inquiries(broker_reg_no):
    """내 매물에 들어온 문의. 테이블 3개(inquiry, property, member)를 조인해
    문의자 이름·연락처와 매물 주소를 함께 보여준다."""
    sql = """
        SELECT i.inquiry_id, i.inquiry_date, i.visit_date, i.content,
               p.property_id, p.base_address, p.detail_address, p.deal_status,
               m.member_id, m.name, m.phone
        FROM inquiry i
        JOIN property p ON p.property_id = i.property_id
        JOIN member   m ON m.member_id   = i.member_id
        WHERE p.broker_reg_no = %s
        ORDER BY i.inquiry_date DESC, i.inquiry_id DESC
    """
    return fetch_all(sql, (broker_reg_no,))


# ---------------------------------------------------------------------
# 4.4 내 매물 · 거래상태 변경 (공인중개사)
# ---------------------------------------------------------------------
def get_my_properties(broker_reg_no):
    """내 매물 목록 + 문의 수 + 리뷰 수 + 아직 끝나지 않은 계약의 종료일."""
    sql = """
        SELECT p.property_id, p.base_address, p.detail_address, p.deposit, p.monthly_rent,
               p.deal_status, p.registered_date,
               (SELECT COUNT(*) FROM inquiry i WHERE i.property_id = p.property_id) AS inquiry_count,
               (SELECT COUNT(*) FROM review  r WHERE r.property_id = p.property_id) AS review_count,
               (SELECT MAX(c.end_date) FROM contract c
                WHERE c.property_id = p.property_id AND c.end_date >= CURRENT_DATE)  AS active_end
        FROM property p
        WHERE p.broker_reg_no = %s
        ORDER BY p.property_id
    """
    return fetch_all(sql, (broker_reg_no,))


def relist_property(property_id, broker_reg_no):
    """계약이 끝난 매물을 다시 '등록'으로 바꾼다. 바뀐 행 수를 돌려준다.

    조건 네 가지를 모두 만족해야 바뀐다.
      내 매물이다 / 지금 '계약완료'다 / 아직 끝나지 않은 계약(계약 중이거나 입주 전)이 없다
    하나라도 아니면 0행이 바뀌고, 화면은 "아직 계약 기간 중"이라고 알려준다.
    (기획안은 '지금 계약 기간 중'만 막았지만, 입주 전 계약이 있는 방을 다시 내놓는 것도 막도록 넓혔다)
    """
    sql = """
        UPDATE property p
        SET deal_status = '등록'
        WHERE p.property_id = %s
          AND p.broker_reg_no = %s
          AND p.deal_status = '계약완료'
          AND NOT EXISTS (SELECT 1 FROM contract c
                          WHERE c.property_id = p.property_id
                            AND c.end_date >= CURRENT_DATE)
    """
    return execute(sql, (property_id, broker_reg_no))


# ---------------------------------------------------------------------
# [Flask 버전에서 추가] 로그인 유지 (login_session 테이블)
#   token_hash : 쿠키에 든 토큰의 SHA-256 해시. 토큰 원본은 DB에 저장하지 않는다.
# ---------------------------------------------------------------------
SESSION_DAYS = 7


def create_session(token_hash, member_id):
    """로그인 성공 시 세션 한 행을 만든다. 만료일시는 지금부터 7일 뒤.

    같은 트랜잭션에서 이미 만료된 세션들을 지워 테이블이 계속 커지지 않게 한다.
    """
    with transaction() as cur:
        cur.execute("DELETE FROM login_session WHERE expires_at < now()")
        cur.execute(
            """
            INSERT INTO login_session (token_hash, member_id, expires_at)
            VALUES (%s, %s, now() + make_interval(days => %s))
            """,
            (token_hash, member_id, SESSION_DAYS),
        )


def get_session_member(token_hash):
    """쿠키의 토큰으로 로그인한 회원을 찾는다. 없거나 만료됐으면 None.

    만료 판단(expires_at > now())을 DB가 한다. 쿠키의 만료일은 브라우저가 지키는 것이라
    사용자가 바꿀 수 있지만, 이 조건은 서버에서만 바꿀 수 있다.
    """
    sql = """
        SELECT m.member_id, m.name, m.member_type, b.broker_reg_no
        FROM login_session s
        JOIN member m ON m.member_id = s.member_id
        LEFT OUTER JOIN broker b ON b.member_id = m.member_id
        WHERE s.token_hash = %s
          AND s.expires_at > now()
    """
    return fetch_one(sql, (token_hash,))


def delete_session(token_hash):
    """로그아웃: 세션 행을 지운다. 이 순간부터 같은 쿠키가 어디에 남아 있어도 통하지 않는다."""
    return execute("DELETE FROM login_session WHERE token_hash = %s", (token_hash,))
