"""
register.py : [공인중개사] 매물 등록

잘못된 입력은 두 겹으로 막는다 (11월 27일 결정).
  1차 화면: 금액은 0 미만을 못 고르고, 옵션은 정해진 목록에서만 고르고, 우편번호는 저장 전에 검사
  2차 DB  : 같은 규칙의 CHECK 제약조건 (화면 검사를 빠져나간 값이 있어도 저장되지 않음)
"""
import psycopg2
import streamlit as st

from db import friendly_error
from queries import OPTION_NAMES, register_property
from ui import hero

hero("🏠 매물 등록", "등록하면 임차인의 매물 검색에 바로 나타나요.")

# 저장에 성공하면 form의 이름(key)을 바꿔서 입력칸을 비운다.
# clear_on_submit=True를 쓰면 검사에 걸렸을 때도 입력한 값이 다 지워져서 쓰지 않았다.
form_no = st.session_state.setdefault("register_form_no", 0)

if "registered_id" in st.session_state:
    st.success(f'{st.session_state.pop("registered_id")}번 매물이 등록되었습니다. '
               "임차인의 매물 검색에 바로 나타납니다.", icon=":material/check_circle:")

with st.form(f"register_form_{form_no}", border=False):
    with st.container(border=True):
        st.markdown("##### :material/payments: 금액 :gray[(단위: 만원)]")
        c1, c2, c3 = st.columns(3)
        deposit = c1.number_input("보증금", min_value=0, step=50, value=None, placeholder="예: 300")
        monthly_rent = c2.number_input("월세", min_value=0, step=5, value=None, placeholder="예: 40")
        maintenance_fee = c3.number_input("관리비", min_value=0, step=1, value=0)

    with st.container(border=True):
        st.markdown("##### :material/location_on: 위치와 크기")
        c1, c2 = st.columns([1, 3])
        zip_code = c1.text_input("우편번호", max_chars=5, placeholder="46241")
        base_address = c2.text_input("기본주소", max_chars=200, placeholder="부산 금정구 …")
        c1, c2 = st.columns([3, 1])
        detail_address = c1.text_input("상세주소 (선택)", max_chars=100, placeholder="301호")
        area = c2.number_input("면적 (㎡)", min_value=0.0, max_value=999.99, step=0.5,
                               value=None, placeholder="19.8")

    with st.container(border=True):
        st.markdown("##### :material/checklist: 옵션 :gray[(있는 것을 모두 눌러 주세요)]")
        options = st.pills("옵션", OPTION_NAMES, selection_mode="multi", label_visibility="collapsed")

    submitted = st.form_submit_button("매물 등록하기", type="primary", icon=":material/add_home:",
                                      use_container_width=True)

if submitted:
    # 1차 검사: 화면에서 바로 알려줄 수 있는 것
    problems = []
    if deposit is None or monthly_rent is None or area is None:
        problems.append("보증금·월세·면적을 모두 입력해 주세요.")
    if not (zip_code.isdigit() and len(zip_code) == 5):
        problems.append("우편번호는 숫자 5자리입니다.")
    if not base_address.strip():
        problems.append("기본주소를 입력해 주세요.")

    if problems:
        for p in problems:
            st.warning(p)
    else:
        try:
            new_id = register_property(
                st.session_state["broker_reg_no"],     # 로그인한 중개사 (화면 입력이 아님)
                int(deposit), int(monthly_rent), area, int(maintenance_fee),
                zip_code, base_address.strip(),
                detail_address.strip() or None,        # 비우면 NULL로 저장
                options or [],
            )
        except psycopg2.Error as e:
            # 2차 검사: DB 제약조건에 걸린 경우
            st.error(friendly_error(e))
        else:
            st.session_state["registered_id"] = new_id
            st.session_state["register_form_no"] += 1
            st.rerun()
