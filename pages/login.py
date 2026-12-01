"""
login.py : 첫 화면 (로그인 전)

처음 들어온 사람이 "어떤 사이트인지"를 먼저 알 수 있게
사이트 소개 · 이용 방법 · 지금 올라온 매물 미리보기를 보여주고, 오른쪽에 로그인 칸을 둔다.
(회원가입은 일정표 4번 단계에서 이 화면에 추가한다)
"""
import bcrypt
import psycopg2
import streamlit as st

from db import friendly_error
from queries import get_login_member, get_site_stats, search_properties, signup_member
from ui import hero, property_card


def start_session(member):
    """로그인 상태로 만든다: 회원 정보를 session_state에 넣고 화면을 다시 그린다."""
    st.session_state["member_id"] = member["member_id"]
    st.session_state["name"] = member["name"]
    st.session_state["member_type"] = member["member_type"]
    st.session_state["broker_reg_no"] = member["broker_reg_no"]   # 임차인은 None
    st.rerun()   # 다시 그리면 app.py가 회원유형에 맞는 메뉴를 보여준다


def login_box():
    """로그인 칸."""
    with st.form("login_form"):
        member_id = st.text_input("아이디", placeholder="아이디를 입력하세요")
        password = st.text_input("비밀번호", type="password", placeholder="비밀번호를 입력하세요")
        submitted = st.form_submit_button("로그인", type="primary", use_container_width=True)

    if submitted:
        if not member_id or not password:
            st.warning("아이디와 비밀번호를 모두 입력해 주세요.")
            return
        try:
            member = get_login_member(member_id.strip())
        except psycopg2.OperationalError:
            st.error("DB에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.")
            return

        # 저장된 해시와 입력한 비밀번호를 bcrypt로 비교한다 (원문 비밀번호는 DB에 없다)
        if member and bcrypt.checkpw(password.encode(), member["password_hash"].encode()):
            start_session(member)
        else:
            # 아이디가 없는 경우와 비밀번호가 틀린 경우를 구분하지 않는다
            # (구분하면 가입된 아이디를 하나씩 대입해 찾아낼 수 있다)
            st.error("아이디 또는 비밀번호가 틀렸습니다.")

    with st.expander("시연용 계정 (비밀번호는 모두 1234)", icon=":material/key:"):
        st.markdown(
            """
| 구분 | 아이디 |
|---|---|
| :blue-badge[공인중개사] | `hanbit_re` |
| :orange-badge[임차인] | `minji` (계약 있음) |
| :orange-badge[임차인] | `hana` (계약 없음) |
"""
        )


def signup_box():
    """회원가입 칸. 가입에 성공하면 바로 로그인 상태가 된다.

    화면에서 먼저 확인하는 것: 빈칸, 비밀번호 확인
    DB가 확인하는 것: 아이디·이메일·중개등록번호 중복, 연락처 형식 (제약조건 이름 → 한국어 문장)
    """
    member_type = st.radio("회원 유형", ["임차인", "공인중개사"], horizontal=True, key="signup_type")

    with st.form("signup_form"):
        new_id = st.text_input("아이디", max_chars=20)
        pw1 = st.text_input("비밀번호 (4자 이상)", type="password")
        pw2 = st.text_input("비밀번호 확인", type="password")
        name = st.text_input("이름", max_chars=30)
        phone = st.text_input("연락처", max_chars=13, placeholder="010-0000-0000")
        email = st.text_input("이메일", max_chars=100)

        reg_no = office = location = None
        if member_type == "공인중개사":
            st.markdown("**중개사무소 정보**")
            reg_no = st.text_input("중개등록번호", max_chars=20, placeholder="26410-2026-00000")
            office = st.text_input("사무소 이름", max_chars=50)
            location = st.text_input("사무소 위치", max_chars=200)

        submitted = st.form_submit_button("가입하기", type="primary", use_container_width=True)

    if not submitted:
        return

    required = [new_id, pw1, name, phone, email]
    if member_type == "공인중개사":
        required += [reg_no, office, location]
    if not all(v and v.strip() for v in required):
        st.warning("모든 칸을 입력해 주세요.")
    elif len(pw1) < 4:
        st.warning("비밀번호는 4자 이상으로 정해 주세요.")
    elif pw1 != pw2:
        st.warning("비밀번호 확인이 일치하지 않습니다.")
    else:
        # 비밀번호 원문은 저장하지 않고, bcrypt 해시(60자)로 바꿔서 저장한다
        pw_hash = bcrypt.hashpw(pw1.encode(), bcrypt.gensalt()).decode()
        try:
            signup_member(new_id.strip(), pw_hash, name.strip(), phone.strip(), email.strip(), member_type,
                          reg_no.strip() if reg_no else None,
                          office.strip() if office else None,
                          location.strip() if location else None)
        except psycopg2.Error as e:
            st.error(friendly_error(e))
        else:
            start_session({"member_id": new_id.strip(), "name": name.strip(), "member_type": member_type,
                           "broker_reg_no": reg_no.strip() if reg_no else None})


# ---------------------------------------------------------------------
# 1. 무슨 사이트인지 (배너 + 소개 + 로그인)
# ---------------------------------------------------------------------
hero("우리 학교 앞 원룸, 세입자 후기로 알아보기",
     "부산외대 앞 원룸을 고를 때, 중개사 설명만 믿지 말고 먼저 살아 본 세입자의 후기까지 확인하세요.", big=True)

left, right = st.columns([3, 2], gap="large")

with left:
    st.markdown("### 캠퍼스 하우스는 살아 본 사람만 후기를 남겨요")
    st.markdown(
        "캠퍼스 하우스는 대학가 원룸 **중개**와 **거주 후기**를 한곳에 모은 서비스예요.  \n"
        "후기는 이 사이트에서 **실제로 계약한 세입자만** 쓸 수 있어서, "
        "광고나 지어낸 후기가 섞이지 않아요."
    )

    try:
        stats = get_site_stats()
    except psycopg2.Error:
        stats = None

    if stats:
        c1, c2, c3 = st.columns(3)
        for col, value, label in [(c1, stats["open_count"], "지금 구할 수 있는 방"),
                                  (c2, stats["review_count"], "세입자 후기"),
                                  (c3, stats["broker_count"], "함께하는 중개사무소")]:
            col.html(f'<div class="ch-stat">{value}</div><div class="ch-stat-label">{label}</div>')

    st.markdown("#### 이렇게 이용해요")
    t1, t2 = st.tabs(["방을 구하는 학생", "공인중개사"])
    with t1:
        st.html(
            '<p><span class="ch-step-no">1</span><b>조건으로 찾기</b> — 월세·보증금 한도와 꼭 필요한 옵션을 고르면 바로 걸러져요.</p>'
            '<p><span class="ch-step-no">2</span><b>후기 확인·문의</b> — 먼저 살아 본 세입자의 평점과 후기를 보고, 중개사에게 상담을 신청해요.</p>'
            '<p><span class="ch-step-no">3</span><b>계약 후 후기 남기기</b> — 계약한 방은 내 리뷰 화면에서 후기를 남길 수 있어요.</p>'
        )
    with t2:
        st.html(
            '<p><span class="ch-step-no">1</span><b>매물 등록</b> — 금액·위치·옵션을 입력하면 학생들의 검색에 바로 나타나요.</p>'
            '<p><span class="ch-step-no">2</span><b>문의 확인</b> — 들어온 상담 문의와 방문 희망일을 한눈에 봐요.</p>'
            '<p><span class="ch-step-no">3</span><b>계약 등록</b> — 계약을 등록하면 매물이 자동으로 계약완료 상태가 돼요.</p>'
        )

with right:
    tab_login, tab_signup = st.tabs(["로그인", "회원가입"])
    with tab_login:
        login_box()
    with tab_signup:
        signup_box()

# ---------------------------------------------------------------------
# 2. 지금 올라온 매물 미리보기 (로그인 없이 볼 수 있음, 상세·후기는 로그인 후)
# ---------------------------------------------------------------------
st.divider()
st.markdown("### 지금 올라온 방")
st.caption("월세가 낮은 순으로 3개만 보여드려요. 상세 정보와 후기는 로그인한 뒤 볼 수 있어요.")

try:
    preview = search_properties(10**9, 10**9, [])[:3]   # 금액 제한 없이 '등록' 매물 전체 → 앞 3개
except psycopg2.Error:
    preview = []

cols = st.columns(3)
for col, r in zip(cols, preview):
    with col.container(border=True):
        property_card(r)
