"""
inquiries.py : [공인중개사] 들어온 문의

내 매물에 들어온 상담 문의를 최근 것부터 보여준다.
문의자 이름·연락처, 매물 주소, 방문 희망일을 한 번에 보려고 테이블 3개(inquiry, property, member)를 조인한다.
"""
from datetime import date

import streamlit as st

from queries import get_broker_inquiries
from ui import hero

hero("들어온 문의", "내 매물에 들어온 상담 문의예요. 방문 희망일이 가까운 문의부터 연락해 보세요.")

rows = get_broker_inquiries(st.session_state["broker_reg_no"])

if not rows:
    st.info("아직 들어온 문의가 없어요.", icon=":material/inbox:")
    st.stop()

# 매물별로 걸러 보기 (전체 / 1번 / 3번 …)
labels = {"전체": "전체"}
for r in rows:
    labels.setdefault(r["property_id"], f'{r["property_id"]}번 · {r["base_address"]} {r["detail_address"] or ""}')
pick = st.selectbox("매물", list(labels), format_func=labels.get)
shown = rows if pick == "전체" else [r for r in rows if r["property_id"] == pick]

today = date.today()
upcoming = sum(1 for r in shown if r["visit_date"] and r["visit_date"] >= today)
c1, c2, c3 = st.columns(3)
c1.metric("문의", f"{len(shown)}건", border=True)
c2.metric("문의한 사람", f"{len({r['member_id'] for r in shown})}명", border=True)   # 같은 사람이 여러 번 문의해도 한 명
c3.metric("다가오는 방문", f"{upcoming}건", border=True)

for r in shown:
    with st.container(border=True):
        left, right = st.columns([3, 2])
        left.markdown(f'**{r["name"]}** :gray[({r["member_id"]})] · :material/call: {r["phone"]}  \n'
                      f':gray[{r["property_id"]}번 · {r["base_address"]} {r["detail_address"] or ""}]')
        left.write(r["content"])

        right.markdown(f':gray[문의일] {r["inquiry_date"]}')
        if r["visit_date"] is None:
            right.markdown(":gray-badge[방문 없이 상담만]")
        elif r["visit_date"] < today:
            right.markdown(f':gray-badge[방문 희망 {r["visit_date"]} · 지남]')
        else:
            right.markdown(f':orange-badge[방문 희망 {r["visit_date"]}]')
        if r["deal_status"] == "계약완료":
            right.markdown(":blue-badge[이 매물은 계약완료]")

st.caption("계약이 정해지면 '계약 등록' 화면에서 이 문의자를 눌러 바로 계약을 등록할 수 있어요.")
