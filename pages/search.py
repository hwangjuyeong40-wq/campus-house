"""
search.py : [임차인] 매물 검색

조건을 바꾸면 바로 결과 카드가 바뀌고, 카드의 "자세히 보기"를 누르면 상세 창이 뜬다.
상담 문의(일정표 4번)와 리뷰 작성(일정표 3번)은 이 상세 창 안에 붙인다.
"""
from datetime import date

import psycopg2
import streamlit as st

from db import friendly_error
from queries import (OPTION_NAMES, add_inquiry, get_price_limits, search_properties,
                     get_property_detail, get_property_reviews)
from ui import hero, money, mask_name, option_badges, property_card, stars

CARDS_PER_ROW = 3


@st.dialog("매물 상세", width="large")
def show_detail(property_id):
    """상세 창. st.dialog를 쓰면 검색 결과를 그대로 둔 채 위에 창이 열린다."""
    detail = get_property_detail(property_id)
    reviews = get_property_reviews(property_id)

    photo_no = (property_id - 1) % 6 + 1    # 카드와 같은 예시 사진
    st.image(f"static/img/room{photo_no}.jpg", caption="예시 이미지 (실제 매물 사진이 아닙니다)",
             use_container_width=True)

    st.markdown(f'<div class="ch-price"><small>월세</small>{detail["monthly_rent"]}만원</div>',
                unsafe_allow_html=True)
    st.markdown(f'#### {detail["base_address"]} {detail["detail_address"] or ""}')

    c1, c2, c3 = st.columns(3)
    c1.metric("보증금", money(detail["deposit"]), border=True)
    c2.metric("관리비", money(detail["maintenance_fee"]), border=True)
    c3.metric("면적", f'{float(detail["area"]):g}㎡', border=True)

    st.markdown("**옵션**")
    st.markdown(option_badges(detail["options"]) if detail["options"] else ":gray[없음]",
                unsafe_allow_html=True)
    st.markdown(
        f':material/storefront: **{detail["office_name"]}** · :material/call: {detail["broker_phone"]}  \n'
        f':gray[우편번호 {detail["zip_code"]} · {detail["registered_date"]} 등록 · 매물번호 {property_id}]'
    )

    st.divider()
    if reviews:
        avg = sum(r["rating"] for r in reviews) / len(reviews)
        st.markdown(f"#### 거주 리뷰 :orange[★ {avg:.1f}] :gray[({len(reviews)}건)]")
    else:
        st.markdown("#### 거주 리뷰")
        st.caption("아직 작성된 리뷰가 없습니다. 이 집에 살아 본 첫 번째 리뷰어가 되어 주세요.")

    for rv in reviews:
        with st.container(border=True):
            st.markdown(f'{stars(rv["rating"])} &nbsp; **{mask_name(rv["name"])}** :gray[· {rv["created_date"]}]')
            st.write(rv["review_text"])

    # -----------------------------------------------------------------
    # 상담 문의 (보완 16~21): 내용은 필수, 방문희망일은 비워도 된다
    # -----------------------------------------------------------------
    st.divider()
    st.markdown("#### 중개사에게 상담 문의")
    with st.form(f"inquiry_form_{property_id}"):
        content = st.text_area("문의 내용", max_chars=500,
                               placeholder="예: 이번 주말에 방 보러 가도 될까요? 관리비에 인터넷이 포함인가요?")
        # value=None → 빈 칸으로 시작. 고르지 않으면 None이 넘어가 DB에 NULL(방문 없이 상담만)로 저장된다
        # min_value=오늘 → 지난 날짜는 달력에서 고를 수 없다 (DB의 chk_inquiry_visit과 같은 규칙을 화면에서도)
        visit = st.date_input("방문 희망일 (선택)", value=None, min_value=date.today())
        sent = st.form_submit_button("문의 보내기", type="primary", icon=":material/send:")

    if sent:
        if not content.strip():
            st.warning("문의 내용을 입력해 주세요.")
        else:
            try:
                add_inquiry(st.session_state["member_id"], property_id, content.strip(), visit)
            except psycopg2.Error as e:
                st.error(friendly_error(e))
            else:
                when = f"{visit} 방문 희망으로" if visit else "방문 없이 상담으로"
                st.success(f"{detail['office_name']}에 {when} 문의를 보냈어요. 중개사가 연락처로 연락드릴 거예요.",
                           icon=":material/check_circle:")


# ---------------------------------------------------------------------
# 화면
# ---------------------------------------------------------------------
hero("우리 학교 앞 원룸 세입자 후기로 알아보기",
     "조건을 고르면 바로 결과가 바뀌어요. 마음에 드는 방은 ‘자세히 보기’를 눌러 확인하세요.")

try:
    limits = get_price_limits()
except psycopg2.Error:
    st.error("DB에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요.")
    st.stop()

max_dep_all = max(int(limits["max_deposit"]), 50)
max_rent_all = max(int(limits["max_rent"]), 5)

# 검색 조건: 슬라이더와 옵션 버튼. 값을 바꾸면 바로 다시 검색한다.
with st.container(border=True):
    c1, c2 = st.columns(2)
    max_rent = c1.slider(":material/payments: 월세 최대", 0, max_rent_all, max_rent_all, step=5,
                         format="%d만원")
    max_deposit = c2.slider(":material/savings: 보증금 최대", 0, max_dep_all, max_dep_all, step=50,
                            format="%d만원")
    options = st.pills(":material/checklist: 꼭 있어야 하는 옵션", OPTION_NAMES, selection_mode="multi")

rows = search_properties(max_deposit, max_rent, options)

top_l, top_r = st.columns([3, 1], vertical_alignment="bottom")
top_l.markdown(f"### 매물 :orange[{len(rows)}]건")
order = top_r.selectbox("정렬", ["월세 낮은 순", "평점 높은 순", "최근 등록 순"], label_visibility="collapsed")

if not rows:
    st.info("조건에 맞는 매물이 없어요. 금액을 늘리거나 옵션을 줄여 보세요.", icon=":material/search_off:")
    st.stop()

# 정렬은 이미 가져온 몇 건 안 되는 결과를 파이썬에서 다시 줄 세운다 (SQL을 다시 보내지 않음)
if order == "평점 높은 순":
    rows.sort(key=lambda r: (r["avg_rating"] is None, -(r["avg_rating"] or 0)))
elif order == "최근 등록 순":
    rows.sort(key=lambda r: r["registered_date"], reverse=True)

# 결과 카드 (한 줄에 3개)
for start in range(0, len(rows), CARDS_PER_ROW):
    cols = st.columns(CARDS_PER_ROW)
    for col, r in zip(cols, rows[start:start + CARDS_PER_ROW]):
        with col.container(border=True):
            property_card(r)

            if st.button("자세히 보기", key=f'detail_{r["property_id"]}',
                         icon=":material/arrow_forward:", use_container_width=True):
                st.session_state["selected_property"] = r["property_id"]
                show_detail(r["property_id"])
