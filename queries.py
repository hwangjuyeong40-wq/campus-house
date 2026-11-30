"""
queries.py : 기능별 SQL을 모아 둔 파일.

화면 파일에는 SQL을 쓰지 않고, 여기 있는 함수만 부른다.
SQL을 고칠 때 이 파일만 보면 되고, 보고서에 SQL을 정리할 때도 이 파일을 그대로 쓸 수 있다.
모든 값은 %s 자리표시자로 넘겨 SQL 인젝션을 막는다.
"""
from db import fetch_all, fetch_one, transaction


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
