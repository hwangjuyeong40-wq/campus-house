"""
app.py : 캠퍼스 하우스 시작 파일.

로그인 여부와 회원유형(st.session_state["member_type"])을 보고
메뉴에 보여줄 화면 목록을 정한다. 다른 유형의 화면은 메뉴에 아예 나타나지 않는다.

실행: streamlit run app.py
"""
import streamlit as st

from ui import apply_style

st.set_page_config(page_title="캠퍼스 하우스", page_icon=":material/cottage:", layout="wide")
apply_style()   # 카드 그림자·배너 등 공통 CSS


def logout():
    """session_state를 비우면 로그인 전 상태로 돌아간다."""
    st.session_state.clear()
    st.rerun()


# 화면 목록 (파일 경로, 메뉴 이름, 아이콘)
login_page = st.Page("pages/login.py", title="캠퍼스 하우스", icon=":material/home:")

tenant_pages = [
    st.Page("pages/search.py", title="매물 검색", icon=":material/search:", default=True),
    st.Page("pages/my_reviews.py", title="내 리뷰", icon=":material/rate_review:"),
]

broker_pages = [
    st.Page("pages/my_properties.py", title="내 매물", icon=":material/home_work:", default=True),
    st.Page("pages/register.py", title="매물 등록", icon=":material/add_home:"),
    st.Page("pages/inquiries.py", title="들어온 문의", icon=":material/forum:"),
    st.Page("pages/contract.py", title="계약 등록", icon=":material/contract:"),
]

member_type = st.session_state.get("member_type")

if member_type == "임차인":
    pages = tenant_pages
elif member_type == "공인중개사":
    pages = broker_pages
else:
    pages = [login_page]

# 로그인한 경우 사이드바에 이름과 로그아웃 버튼
if member_type:
    with st.sidebar:
        badge = "orange" if member_type == "임차인" else "blue"
        st.markdown(f"### {st.session_state['name']}님\n:{badge}-badge[{member_type}]")
        if st.button("로그아웃", icon=":material/logout:", use_container_width=True):
            logout()

st.navigation(pages).run()
