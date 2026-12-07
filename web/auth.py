"""
auth.py : 로그인 유지 (쿠키 + login_session 테이블)

흐름
  1. 로그인 성공     → 무작위 토큰을 만들어 해시는 DB에, 원본은 쿠키에 저장 (start_login)
  2. 모든 요청 직전  → 쿠키의 토큰으로 DB에서 회원을 찾아 g.user에 넣음 (load_user)
  3. 로그아웃        → DB 행 삭제 + 쿠키 삭제 (end_login)
  4. 화면마다        → @login_required("임차인") 처럼 들어올 수 있는 회원유형을 검사

Streamlit 버전의 session_state(브라우저 탭 연결에만 있어서 새로고침하면 사라짐)를 대신한다.
"""
import hashlib
import secrets
from functools import wraps

from flask import flash, g, redirect, request, url_for

from queries import SESSION_DAYS, create_session, delete_session, get_session_member

COOKIE_NAME = "ch_session"


def hash_token(token):
    """토큰 → SHA-256 해시 (16진수 64자). DB에는 이 값만 저장한다.

    비밀번호는 bcrypt(일부러 느린 해시)를 쓰지만, 토큰은 43자 무작위라 추측이 불가능해서
    빠른 SHA-256으로 충분하다. 요청마다 검사하므로 빠른 쪽이 낫다.
    """
    return hashlib.sha256(token.encode()).hexdigest()


def start_login(response, member_id):
    """로그인 성공 처리: 세션 행을 만들고, 응답에 쿠키를 붙인다."""
    token = secrets.token_urlsafe(32)          # 추측할 수 없는 무작위 문자열 (43자)
    create_session(hash_token(token), member_id)
    response.set_cookie(
        COOKIE_NAME, token,
        max_age=SESSION_DAYS * 24 * 3600,      # 7일 (브라우저를 닫아도 남음)
        httponly=True,                         # 화면의 자바스크립트가 읽을 수 없음
        secure=request.is_secure,              # https(Render)에서는 https로만 전송
        samesite="Lax",                        # 다른 사이트에서 보낸 제출(POST)에는 붙지 않음
    )
    return response


def end_login(response):
    """로그아웃: DB의 세션 행을 지우고 쿠키도 지운다."""
    token = request.cookies.get(COOKIE_NAME)
    if token:
        delete_session(hash_token(token))
    response.delete_cookie(COOKIE_NAME)
    return response


def load_user():
    """모든 요청 직전에 실행 (app.py의 before_request).

    쿠키가 있으면 DB에서 회원을 찾아 g.user에 넣는다. 찾지 못하면(만료·로그아웃·가짜 쿠키) None.
    g는 요청 하나 동안만 살아 있는 보관함이라, 화면 함수와 HTML에서 g.user로 꺼내 쓴다.
    """
    g.user = None
    token = request.cookies.get(COOKIE_NAME)
    if token:
        g.user = get_session_member(hash_token(token))


def home_for(user):
    """회원유형별 첫 화면 주소."""
    if user is None:
        return url_for("index")
    return url_for("broker_properties") if user["member_type"] == "공인중개사" else url_for("search")


def login_required(member_type):
    """이 화면에 들어올 수 있는 회원유형을 정한다.

    Streamlit 버전은 메뉴에 안 보이게만 하면 됐지만, 웹에서는 주소를 직접 입력할 수 있다.
    그래서 메뉴와 별개로 서버가 요청마다 확인한다 (테스트 X3, X4).

        @app.route("/my-reviews")
        @login_required("임차인")
        def my_reviews(): ...
    """
    def decorator(view):
        @wraps(view)
        def wrapper(*args, **kwargs):
            if g.user is None:
                flash("로그인이 필요해요.", "warning")
                return redirect(url_for("index"))
            if g.user["member_type"] != member_type:
                flash(f"{member_type} 회원만 볼 수 있는 화면이에요.", "error")
                return redirect(home_for(g.user))
            return view(*args, **kwargs)
        return wrapper
    return decorator
