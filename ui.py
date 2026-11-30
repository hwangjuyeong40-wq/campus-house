"""
ui.py : 여러 화면에서 같이 쓰는 화면 꾸미기 도구.

색상·글꼴의 기본값은 .streamlit/config.toml에서 정하고,
config로 안 되는 세부 모양(카드 그림자, 상단 배너)만 여기 CSS로 더한다.
"""
import streamlit as st

def option_badges(options):
    """옵션 이름 목록 → 노란 직사각형 태그가 이어진 HTML 한 줄.

    처음에는 옵션마다 색과 아이콘을 달리했지만, 한 가지 색으로 통일하는 편이
    더 차분하고 정보(어떤 옵션이 있는지)에 눈이 간다는 의견에 따라 바꿨다 (12월 1일).
    """
    return "".join(f'<span class="ch-tag">{name}</span>' for name in options)


def money(manwon):
    """만원 단위 숫자 → 1,000만원"""
    return f"{manwon:,}만원"


def mask_name(name):
    """리뷰 작성자 이름의 가운데를 가린다. 이민지 → 이*지, 김수 → 김*, 남궁민수 → 남**수

    DB의 이름은 그대로 두고 화면에 보여줄 때만 가린다 (11월 27일 결정).
    """
    if not name:
        return ""
    if len(name) <= 2:
        return name[0] + "*"
    return name[0] + "*" * (len(name) - 2) + name[-1]


def stars(rating):
    """평점 → 주황 별 (꽉 찬 별 + 빈 별)"""
    return f':orange[{"★" * rating}]:gray[{"☆" * (5 - rating)}]'


def apply_style():
    """모든 화면 공통 CSS. app.py에서 한 번 부른다."""
    st.html(
        """
<style>
/* 테두리 있는 컨테이너(매물 카드 등)에 은은한 그림자와 마우스 올렸을 때 떠오르는 효과 */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"]) {
    background: #FFFFFF;
    box-shadow: 0 2px 10px rgba(255, 107, 61, 0.06);
    transition: transform .15s ease, box-shadow .15s ease;
}
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > div[data-testid="stVerticalBlock"]):hover {
    box-shadow: 0 8px 24px rgba(255, 107, 61, 0.16);
    transform: translateY(-2px);
}

/* 옵션 태그: 노란색 직사각형 (카드·상세 창) */
.ch-tag {
    display: inline-block;
    background: #FFF1C2;
    color: #7A5A00;
    font-size: .85rem;
    font-weight: 600;
    padding: .18rem .55rem;
    margin: 0 .3rem .3rem 0;
    border-radius: 3px;
}

/* 옵션 고르는 버튼(st.pills)도 같은 직사각형 모양으로 */
div[data-testid="stButtonGroup"] button {
    border-radius: 3px !important;
}
/* 고른 옵션은 태그와 같은 노란색 */
div[data-testid="stButtonGroup"] button[aria-pressed="true"] {
    background: #FFF1C2 !important;
    color: #7A5A00 !important;
    border-color: #F5B700 !important;
}

/* 첫 화면: 이용 단계 번호 */
.ch-step-no {
    display: inline-block; width: 1.7rem; height: 1.7rem; line-height: 1.7rem;
    text-align: center; border-radius: 3px;
    background: #FF6B3D; color: #FFFFFF; font-weight: 800; font-size: .9rem; margin-right: .45rem;
}
.ch-stat { font-size: 1.9rem; font-weight: 800; color: #FF6B3D; line-height: 1.1; }
.ch-stat-label { font-size: .9rem; font-weight: 600; color: #5B6170; }

/* 상단 배너: 방 사진 위에 어두운 막을 덮고 흰 글씨 (사진: static/img/hero.jpg, AI 생성 예시 이미지) */
.ch-hero {
    background:
        linear-gradient(rgba(20, 16, 12, .55), rgba(20, 16, 12, .35)),
        url('/app/static/img/hero.jpg') center 60% / cover no-repeat;
    border-radius: .6rem;
    padding: 2.6rem 2.2rem;
    color: #FFFFFF;
    margin-bottom: 1.2rem;
}
.ch-hero.big { padding: 5.5rem 2rem; text-align: center; }
.ch-hero h1 { color: #FFFFFF; font-size: 1.9rem; font-weight: 800; margin: 0 0 .4rem 0; padding: 0;
              text-shadow: 0 2px 12px rgba(0,0,0,.35); }
.ch-hero.big h1 { font-size: 2.6rem; }
.ch-hero p  { color: #F4EEE9; font-size: 1.05rem; font-weight: 500; margin: 0; }

/* 매물 카드 위쪽 사진 */
.ch-photo {
    position: relative; height: 170px; border-radius: .5rem; overflow: hidden;
    background-size: cover; background-position: center; margin-bottom: .6rem;
}
.ch-photo .ch-addr {
    position: absolute; left: 0; right: 0; bottom: 0; padding: 1.4rem .7rem .5rem .7rem;
    background: linear-gradient(transparent, rgba(0,0,0,.6));
    color: #FFFFFF; font-size: .88rem; font-weight: 600;
}
.ch-photo .ch-sample {
    position: absolute; top: .45rem; right: .45rem; padding: .05rem .4rem; border-radius: 3px;
    background: rgba(0,0,0,.45); color: #FFFFFF; font-size: .7rem; font-weight: 600;
}

/* 카드 안의 큰 월세 숫자 */
.ch-price { font-size: 1.6rem; font-weight: 800; color: #1E2330; line-height: 1.2; }
.ch-price small { font-size: .95rem; font-weight: 600; color: #FF6B3D; margin-right: .25rem; }
.ch-sub { font-size: .92rem; font-weight: 500; color: #5B6170; }
</style>
"""
    )


def property_card(r):
    """매물 카드 본문 (월세, 보증금·관리비·면적, 주소, 평점, 옵션).

    검색 화면과 첫 화면(미리보기)이 같이 쓴다. 버튼은 부르는 쪽에서 붙인다.
    """
    # 매물 테이블에는 사진 칸이 없어서, 매물번호로 예시 사진 6장 중 하나를 고른다 (장식용)
    photo_no = (r["property_id"] - 1) % 6 + 1
    address = f'{r["base_address"]} {r["detail_address"] or ""}'.strip()
    st.html(
        f'<div class="ch-photo" style="background-image:url(\'/app/static/img/room{photo_no}.jpg\')">'
        f'<span class="ch-sample">예시 이미지</span><div class="ch-addr">{address}</div></div>'
        f'<div class="ch-price"><small>월세</small>{r["monthly_rent"]}만원</div>'
        f'<div class="ch-sub">보증금 {r["deposit"]:,} · 관리비 {r["maintenance_fee"]} · '
        f'{float(r["area"]):g}㎡</div>'
    )

    if r["avg_rating"] is not None:
        st.markdown(f':orange-badge[★ {r["avg_rating"]}] :gray[리뷰 {r["review_count"]}건]')
    else:
        st.markdown(":gray-badge[리뷰 없음]")

    st.markdown(option_badges(r["options"]) if r["options"] else ":gray[옵션 없음]",
                unsafe_allow_html=True)


def hero(title, subtitle, big=False):
    """화면 맨 위의 사진 배너. big=True면 첫 화면용으로 크게, 글씨를 가운데에."""
    cls = "ch-hero big" if big else "ch-hero"
    st.html(f'<div class="{cls}"><h1>{title}</h1><p>{subtitle}</p></div>')
