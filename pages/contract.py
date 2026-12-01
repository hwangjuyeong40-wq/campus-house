"""
contract.py : [공인중개사] 계약 등록

1. 내 매물 중 '등록' 상태인 것을 고른다.
2. 계약할 임차인 아이디를 넣는다 (그 매물에 문의한 사람을 눌러서 채울 수도 있다).
3. 계약시작일·종료일을 넣고 등록하면, 계약 저장 + 매물 '계약완료' 변경이 한 트랜잭션으로 실행된다.

날짜 순서(종료일 > 시작일)는 화면에서 미리 막지 않는다.
DB의 CHECK 제약이 거부하고, 같은 트랜잭션의 거래상태 변경도 함께 취소되는 장면을 보여주기 위해서다 (테스트 E5).
"""
from datetime import date, timedelta

import psycopg2
import streamlit as st

from db import friendly_error
from queries import (PropertyNotOpen, get_inquirers, get_member_type, get_my_contracts,
                     get_my_open_properties, register_contract)
from ui import hero

broker = st.session_state["broker_reg_no"]

hero("계약 등록", "계약을 등록하면 매물이 자동으로 '계약완료'가 되고, 임차인은 내 리뷰 화면에서 후기를 쓸 수 있어요.")

# 지난번 등록 결과 (등록 후 화면을 다시 그리기 때문에 session_state에 잠깐 남겨 둔다)
if "contract_done" in st.session_state:
    st.success(st.session_state.pop("contract_done"), icon=":material/check_circle:")

open_props = get_my_open_properties(broker)
if not open_props:
    st.info("지금 계약할 수 있는 매물이 없어요. 모든 매물이 계약완료 상태예요.", icon=":material/info:")
else:
    left, right = st.columns([3, 2], gap="large")

    # -----------------------------------------------------------------
    # 왼쪽: 계약 입력
    # -----------------------------------------------------------------
    with left:
        labels = {p["property_id"]: f'{p["property_id"]}번 · {p["base_address"]} {p["detail_address"] or ""} '
                                    f'(보증금 {p["deposit"]:,} / 월세 {p["monthly_rent"]})'
                  for p in open_props}
        property_id = st.selectbox("계약할 매물", list(labels), format_func=labels.get)

        # 등록 성공 후에는 아이디 칸을 비운다 (위젯을 만들기 전에만 값을 바꿀 수 있어서 다음 화면에서 처리)
        if st.session_state.pop("clear_tenant", False):
            st.session_state["tenant_id"] = ""
        st.text_input("임차인 아이디", key="tenant_id", placeholder="예: hana")

        c1, c2 = st.columns(2)
        start_date = c1.date_input("계약시작일", value=date.today())
        end_date = c2.date_input("계약종료일", value=date.today() + timedelta(days=364))

        if st.button("계약 등록", type="primary", icon=":material/contract:", use_container_width=True):
            tenant = st.session_state["tenant_id"].strip()
            member_type = get_member_type(tenant) if tenant else None

            # 저장 전 확인: 계약 상대가 실제 임차인인지 (공인중개사나 없는 아이디는 거부)
            if not tenant:
                st.warning("임차인 아이디를 입력해 주세요.")
            elif member_type is None:
                st.error("가입되지 않은 아이디입니다.")
            elif member_type != "임차인":
                st.error("임차인 회원만 계약할 수 있습니다.")
            else:
                try:
                    contract_id = register_contract(broker, tenant, property_id, start_date, end_date)
                except PropertyNotOpen:
                    st.error("이미 계약된 매물이거나 내 매물이 아닙니다. 목록을 새로고침해 주세요.")
                except psycopg2.Error as e:
                    # 예: 종료일 ≤ 시작일 → chk_contract_period. 매물 거래상태도 그대로 '등록'
                    st.error(friendly_error(e))
                    st.caption("계약이 저장되지 않았고, 매물 거래상태도 바뀌지 않았어요.")
                else:
                    st.session_state["contract_done"] = (
                        f"{contract_id}번 계약을 등록했어요. {property_id}번 매물은 이제 '계약완료' 상태예요.")
                    st.session_state["clear_tenant"] = True
                    st.rerun()

    # -----------------------------------------------------------------
    # 오른쪽: 이 매물에 문의한 사람 (누르면 아이디 칸이 채워짐)
    # -----------------------------------------------------------------
    with right:
        st.markdown("##### :material/forum: 이 매물에 문의한 사람")
        inquirers = get_inquirers(property_id)
        if not inquirers:
            st.caption("아직 문의한 사람이 없어요. 아이디를 직접 입력하면 돼요.")

        def fill(member_id):
            st.session_state["tenant_id"] = member_id

        for q in inquirers:
            st.button(f'{q["name"]} ({q["member_id"]}) · 최근 문의 {q["last_inquiry"]}',
                      key=f'pick_{q["member_id"]}', on_click=fill, args=(q["member_id"],),
                      use_container_width=True)

# ---------------------------------------------------------------------
# 아래: 내 매물의 계약 내역
# ---------------------------------------------------------------------
st.divider()
st.markdown("### 계약 내역")
contracts = get_my_contracts(broker)
if not contracts:
    st.caption("아직 계약 내역이 없어요.")
else:
    today = date.today()
    st.dataframe(
        [
            {
                "계약번호": c["contract_id"],
                "매물": f'{c["property_id"]}번 · {c["base_address"]} {c["detail_address"] or ""}'.strip(),
                "임차인": f'{c["name"]} ({c["member_id"]})',
                "계약기간": f'{c["start_date"]} ~ {c["end_date"]}',
                "상태": "입주 전" if c["start_date"] > today else ("계약 중" if c["end_date"] >= today else "종료"),
            }
            for c in contracts
        ],
        hide_index=True,
        use_container_width=True,
    )
