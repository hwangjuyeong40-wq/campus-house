"""
my_reviews.py : [임차인] 내 리뷰
"""
import psycopg2
import streamlit as st

from db import friendly_error
from queries import add_review, delete_my_review, get_my_reviews, get_reviewable_properties, has_moved_in
from ui import hero, stars

me = st.session_state["member_id"]

hero("내 리뷰", "계약해서 살아 본 방에 후기를 남기고, 내가 쓴 후기를 관리해요.")

if "review_msg" in st.session_state:
    st.success(st.session_state.pop("review_msg"), icon=":material/check_circle:")

st.markdown("### 리뷰를 쓸 수 있는 방")
reviewable = get_reviewable_properties(me)

if not reviewable:
    st.caption("지금 리뷰를 쓸 수 있는 방이 없어요. 계약해서 입주한 방만 리뷰를 쓸 수 있고, 한 방에는 리뷰를 하나만 남길 수 있어요.")

for p in reviewable:
    with st.container(border=True):
        st.markdown(f'**{p["base_address"]} {p["detail_address"] or ""}**  \n'
                    f':gray[계약 기간 {p["first_start"]} ~ {p["last_end"]}]')
        with st.form(f'review_form_{p["property_id"]}'):
            rating = st.radio("평점", [5, 4, 3, 2, 1], horizontal=True, format_func=lambda n: "★" * n)
            text = st.text_area("후기", max_chars=1000, placeholder="살아 보니 어땠나요? 소음, 채광, 관리 상태 등을 적어 주세요.")
            submitted = st.form_submit_button("리뷰 등록", type="primary")

        if submitted:
            if not text.strip():
                st.warning("후기 내용을 입력해 주세요.")
            elif not has_moved_in(me, p["property_id"]):
                st.error("입주한 계약 기록이 있는 방만 리뷰를 쓸 수 있어요.")
            else:
                try:
                    add_review(me, p["property_id"], rating, text.strip())
                except psycopg2.Error as e:
                    st.error(friendly_error(e))
                else:
                    st.session_state["review_msg"] = "리뷰를 등록했어요."
                    st.rerun()

st.divider()
st.markdown("### 내가 쓴 리뷰")
mine = get_my_reviews(me)

if not mine:
    st.caption("아직 쓴 리뷰가 없어요.")

for r in mine:
    with st.container(border=True):
        left, right = st.columns([5, 1], vertical_alignment="center")
        left.markdown(f'**{r["base_address"]} {r["detail_address"] or ""}**  \n'
                      f'{stars(r["rating"])} :gray[· {r["created_date"]}]')
        left.write(r["review_text"])
        if right.button("삭제", key=f'del_{r["review_id"]}', icon=":material/delete:"):
            if delete_my_review(r["review_id"], me) == 1:
                st.session_state["review_msg"] = "리뷰를 삭제했어요. 이 방은 다시 '리뷰를 쓸 수 있는 방'에 나타나요."
            st.rerun()
