"""
my_properties.py : [공인중개사] 내 매물 + 거래상태 변경

거래상태는 두 가지뿐이다.
  등록 → 계약완료 : 계약 등록 화면에서 계약을 저장할 때 자동으로 바뀐다 (한 트랜잭션)
  계약완료 → 등록 : 이 화면의 "다시 등록" 버튼. 끝나지 않은 계약이 있으면 DB 조건에 걸려 0행이 바뀐다.
"""
import streamlit as st

from queries import get_my_properties, relist_property
from ui import hero

broker = st.session_state["broker_reg_no"]

hero("내 매물", "내가 등록한 매물의 거래상태와 문의·리뷰 현황이에요.")

if "relist_msg" in st.session_state:
    kind, text = st.session_state.pop("relist_msg")
    (st.success if kind == "ok" else st.warning)(text)

rows = get_my_properties(broker)
if not rows:
    st.info("아직 등록한 매물이 없어요. '매물 등록'에서 첫 매물을 올려 보세요.", icon=":material/add_home:")
    st.stop()

open_n = sum(1 for r in rows if r["deal_status"] == "등록")
c1, c2, c3 = st.columns(3)
c1.metric("내 매물", f"{len(rows)}개", border=True)
c2.metric("검색에 나오는 매물 (등록)", f"{open_n}개", border=True)
c3.metric("계약완료", f"{len(rows) - open_n}개", border=True)

for r in rows:
    with st.container(border=True):
        left, right = st.columns([4, 2], vertical_alignment="center")
        status = ":green-badge[등록]" if r["deal_status"] == "등록" else ":blue-badge[계약완료]"
        left.markdown(
            f'{status} **{r["property_id"]}번 · {r["base_address"]} {r["detail_address"] or ""}**  \n'
            f':gray[보증금 {r["deposit"]:,} · 월세 {r["monthly_rent"]} · 등록일 {r["registered_date"]} · '
            f'문의 {r["inquiry_count"]}건 · 리뷰 {r["review_count"]}건]'
        )

        if r["deal_status"] == "등록":
            right.caption("임차인 검색에 나오는 중이에요.")
        elif r["active_end"]:
            # 아직 끝나지 않은 계약이 있으면 버튼을 보여주지 않는다 (화면에서 1차로 막기)
            right.caption(f"계약 기간 중이에요 (~ {r['active_end']}). 계약이 끝나면 다시 등록할 수 있어요.")
        elif right.button("다시 등록", key=f'relist_{r["property_id"]}', icon=":material/restart_alt:",
                          use_container_width=True):
            # DB에서 한 번 더 확인 (2차): 조건에 맞을 때만 1행이 바뀐다
            if relist_property(r["property_id"], broker) == 1:
                st.session_state["relist_msg"] = ("ok", f'{r["property_id"]}번 매물을 다시 등록했어요. 이제 임차인 검색에 나타나요.')
            else:
                st.session_state["relist_msg"] = ("warn", "아직 끝나지 않은 계약이 있어서 다시 등록할 수 없어요.")
            st.rerun()
