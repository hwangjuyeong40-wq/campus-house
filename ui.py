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

/* 상단 배너 */
.ch-hero {
    background: linear-gradient(120deg, #FF6B3D 0%, #FF9A5A 55%, #FFC36B 100%);
    border-radius: 1.2rem;
    padding: 1.6rem 1.8rem;
    color: #FFFFFF;
    margin-bottom: 1.2rem;
}
.ch-hero h1 { color: #FFFFFF; font-size: 1.9rem; font-weight: 800; margin: 0 0 .3rem 0; padding: 0; }
.ch-hero p  { color: #FFF4EC; font-size: 1.02rem; font-weight: 500; margin: 0; }

/* 카드 안의 큰 월세 숫자 */
.ch-price { font-size: 1.6rem; font-weight: 800; color: #1E2330; line-height: 1.2; }
.ch-price small { font-size: .95rem; font-weight: 600; color: #FF6B3D; margin-right: .25rem; }
.ch-sub { font-size: .92rem; font-weight: 500; color: #5B6170; }
</style>
"""
    )


def hero(title, subtitle):
    """화면 맨 위의 주황 그라데이션 배너"""
    st.html(f'<div class="ch-hero"><h1>{title}</h1><p>{subtitle}</p></div>')
