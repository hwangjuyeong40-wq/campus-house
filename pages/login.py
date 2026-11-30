"""
login.py : 로그인 화면 (회원가입은 일정표 4번 단계에서 이 화면에 추가한다)
"""
import bcrypt
import psycopg2
import streamlit as st

from queries import get_login_member
from ui import hero

_, center, _ = st.columns([1, 2, 1])   # 가운데 좁은 칸에만 그린다

with center:
    hero("🏡 캠퍼스 하우스", "대학가 원룸 중개 · 살아본 사람들의 거주 리뷰")

    with st.form("login_form"):
        member_id = st.text_input("아이디", placeholder="아이디를 입력하세요")
        password = st.text_input("비밀번호", type="password", placeholder="비밀번호를 입력하세요")
        submitted = st.form_submit_button("로그인", type="primary", use_container_width=True)

    if submitted:
        if not member_id or not password:
            st.warning("아이디와 비밀번호를 모두 입력해 주세요.")
        else:
            try:
                member = get_login_member(member_id.strip())
            except psycopg2.OperationalError:
                st.error("DB에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.")
                st.stop()

            # 저장된 해시와 입력한 비밀번호를 bcrypt로 비교한다 (원문 비밀번호는 DB에 없다)
            if member and bcrypt.checkpw(password.encode(), member["password_hash"].encode()):
                st.session_state["member_id"] = member["member_id"]
                st.session_state["name"] = member["name"]
                st.session_state["member_type"] = member["member_type"]
                st.session_state["broker_reg_no"] = member["broker_reg_no"]   # 임차인은 None
                st.rerun()   # 다시 그리면 app.py가 회원유형에 맞는 메뉴를 보여준다
            else:
                # 아이디가 없는 경우와 비밀번호가 틀린 경우를 구분하지 않는다
                # (구분하면 가입된 아이디를 하나씩 대입해 찾아낼 수 있다)
                st.error("아이디 또는 비밀번호가 틀렸습니다.")

    with st.expander("시연용 계정 (비밀번호는 모두 1234)", icon=":material/key:"):
        st.markdown(
            """
| 구분 | 아이디 | 시연 포인트 |
|---|---|---|
| :blue-badge[공인중개사] | `hanbit_re` | 매물 1~4번, 들어온 문의 4건 |
| :orange-badge[임차인] | `minji` | 1번 매물 계약 중, 리뷰 작성함 |
| :orange-badge[임차인] | `hana` | 계약 기록 없음 → 리뷰 작성 거부 |
"""
        )
