"""
app.py : 캠퍼스 하우스 Flask 버전의 중심 파일

Flask의 기본 구조
  브라우저가 주소로 요청을 보낸다 → 그 주소에 연결된 함수가 실행된다 → 함수가 HTML 화면을 돌려준다
  @app.route("/search") 는 "주소 /search로 요청이 오면 아래 함수를 실행하라"는 뜻이다.

  GET  : 화면을 보여 달라는 요청 (주소창에 입력, 링크 클릭)
  POST : 입력칸을 제출하는 요청 (로그인, 매물 등록, 리뷰 작성 …)
         POST를 처리한 뒤에는 결과 화면을 바로 그리지 않고 다른 주소로 보낸다(redirect).
         그래야 새로고침해도 같은 제출이 두 번 되지 않는다 (Post → Redirect → Get).

SQL은 모두 queries.py(Streamlit 버전과 같은 파일)에 있고, 여기서는 부르기만 한다.
"""
import os
from datetime import date, timedelta

import bcrypt
import psycopg2
from flask import Flask, abort, flash, g, redirect, render_template, request, url_for
from markupsafe import Markup
from werkzeug.middleware.proxy_fix import ProxyFix

from auth import end_login, home_for, load_user, login_required, start_login
from db import friendly_error
from queries import (OPTION_NAMES, PropertyNotOpen, add_inquiry, add_review, delete_my_review,
                     get_broker_inquiries, get_inquirers, get_login_member, get_member_type,
                     get_my_contracts, get_my_open_properties, get_my_properties, get_my_reviews,
                     get_price_limits, get_property_detail, get_property_reviews,
                     get_reviewable_properties, get_site_stats, has_moved_in, register_contract,
                     register_property, relist_property, search_properties, signup_member)

app = Flask(__name__)

# 안내 메시지(flash)를 다음 화면까지 전달할 때 서명에 쓰는 비밀 값. Render의 Environment에 넣는다.
app.secret_key = os.environ.get("SECRET_KEY", "local-dev-only")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")

# Render는 앞에 중계 서버를 두고 https를 처리한다. 이 줄이 있어야 request.is_secure가
# 진짜 접속 방식(https)을 알아서, 로그인 쿠키에 secure를 붙일 수 있다.
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# 모든 요청 직전에 쿠키로 로그인한 회원을 찾아 g.user에 넣는다 (auth.py)
app.before_request(load_user)


# ---------------------------------------------------------------------
# HTML에서 쓰는 작은 도구 (Streamlit 버전의 ui.py에 있던 것)
# ---------------------------------------------------------------------
@app.template_filter("money")
def money(manwon):
    """만원 단위 숫자 → 1,000만원"""
    return f"{manwon:,}만원"


@app.template_filter("mask")
def mask_name(name):
    """리뷰 작성자 이름의 가운데를 가린다. 이민지 → 이*지, 김수 → 김*"""
    if not name:
        return ""
    if len(name) <= 2:
        return name[0] + "*"
    return name[0] + "*" * (len(name) - 2) + name[-1]


@app.template_filter("stars")
def stars(rating):
    """평점 → 주황 별 + 회색 빈 별"""
    return Markup(f'<span class="star-on">{"★" * rating}</span><span class="star-off">{"☆" * (5 - rating)}</span>')


@app.template_filter("photo")
def photo(property_id):
    """매물 테이블에 사진 칸이 없어서, 매물번호로 예시 사진 6장 중 하나를 고른다 (장식용)."""
    return url_for("static", filename=f"img/room{(property_id - 1) % 6 + 1}.jpg")


@app.template_filter("area")
def area(value):
    """19.80 → 19.8"""
    return f"{float(value):g}"


@app.context_processor
def common_values():
    """모든 HTML에서 쓸 수 있는 값"""
    return {"today": date.today(), "OPTION_NAMES": OPTION_NAMES}


@app.errorhandler(psycopg2.OperationalError)
def db_down(e):
    """Neon에 연결할 수 없을 때 (잠들었다 깨는 중, 주소 오류 등)"""
    return render_template("error.html", message="DB에 연결할 수 없습니다. 잠시 후 다시 시도해 주세요."), 503


@app.errorhandler(404)
def not_found(e):
    return render_template("error.html", message="찾는 화면이 없어요."), 404


# =====================================================================
# 1. 첫 화면 · 로그인 · 회원가입 · 로그아웃
# =====================================================================
def landing(login_error=None, login_id=""):
    """첫 화면 (로그인 전): 소개 + 통계 + 로그인 칸 + 매물 미리보기 3개"""
    stats = get_site_stats()
    preview = search_properties(10**9, 10**9, [])[:3]   # 금액 제한 없이 '등록' 매물 → 앞 3개
    return render_template("index.html", stats=stats, preview=preview,
                           login_error=login_error, login_id=login_id)


@app.get("/")
def index():
    if g.user:                                   # 이미 로그인했으면 회원유형별 첫 화면으로
        return redirect(home_for(g.user))
    return landing()


@app.post("/login")
def login():
    member_id = request.form.get("member_id", "").strip()
    password = request.form.get("password", "")
    if not member_id or not password:
        return landing("아이디와 비밀번호를 모두 입력해 주세요.", member_id)

    member = get_login_member(member_id)
    # 저장된 해시와 입력한 비밀번호를 bcrypt로 비교한다 (원문 비밀번호는 DB에 없다)
    if member and bcrypt.checkpw(password.encode(), member["password_hash"].encode()):
        response = redirect(home_for(member))
        return start_login(response, member["member_id"])   # 세션 행 + 쿠키

    # 아이디가 없는 경우와 비밀번호가 틀린 경우를 구분하지 않는다
    # (구분하면 가입된 아이디를 하나씩 대입해 찾아낼 수 있다)
    return landing("아이디 또는 비밀번호가 틀렸습니다.", member_id)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    """회원가입. 가입에 성공하면 바로 로그인 상태가 된다.

    화면에서 먼저 확인하는 것: 빈칸, 비밀번호 확인
    DB가 확인하는 것: 아이디·이메일·중개등록번호 중복, 연락처 형식 (제약조건 이름 → 한국어 문장)
    """
    if g.user:
        return redirect(home_for(g.user))
    if request.method == "GET":
        return render_template("signup.html", form={"member_type": "임차인"}, errors=[])

    form = {k: request.form.get(k, "").strip() for k in
            ["member_type", "member_id", "name", "phone", "email", "broker_reg_no", "office_name", "office_location"]}
    pw1, pw2 = request.form.get("pw1", ""), request.form.get("pw2", "")
    is_broker = form["member_type"] == "공인중개사"

    required = [form["member_id"], pw1, form["name"], form["phone"], form["email"]]
    if is_broker:
        required += [form["broker_reg_no"], form["office_name"], form["office_location"]]
    errors = []
    if form["member_type"] not in ("임차인", "공인중개사"):
        errors.append("회원 유형을 골라 주세요.")
    if not all(required):
        errors.append("모든 칸을 입력해 주세요.")
    elif len(pw1) < 4:
        errors.append("비밀번호는 4자 이상으로 정해 주세요.")
    elif pw1 != pw2:
        errors.append("비밀번호 확인이 일치하지 않습니다.")
    if errors:
        return render_template("signup.html", form=form, errors=errors)

    # 비밀번호 원문은 저장하지 않고, bcrypt 해시(60자)로 바꿔서 저장한다
    pw_hash = bcrypt.hashpw(pw1.encode(), bcrypt.gensalt()).decode()
    try:
        signup_member(form["member_id"], pw_hash, form["name"], form["phone"], form["email"],
                      form["member_type"],
                      form["broker_reg_no"] if is_broker else None,
                      form["office_name"] if is_broker else None,
                      form["office_location"] if is_broker else None)
    except psycopg2.Error as e:
        return render_template("signup.html", form=form, errors=[friendly_error(e)])

    flash(f"{form['name']}님, 가입을 환영해요!", "success")
    response = redirect(url_for("broker_properties") if is_broker else url_for("search"))
    return start_login(response, form["member_id"])


@app.post("/logout")
def logout():
    """로그아웃은 POST로만 받는다. GET이면 다른 사이트의 이미지 주소 하나로도 로그아웃시킬 수 있다."""
    response = redirect(url_for("index"))
    return end_login(response)


# =====================================================================
# 2. 임차인: 매물 검색 · 상세(상담 문의) · 내 리뷰
# =====================================================================
@app.get("/search")
@login_required("임차인")
def search():
    """조건은 주소 뒤에 붙는다: /search?max_rent=50&options=에어컨&sort=rating
    그래서 검색 결과 주소를 그대로 복사해 다시 열 수 있다."""
    limits = get_price_limits()
    max_rent_all = max(int(limits["max_rent"]), 5)
    max_dep_all = max(int(limits["max_deposit"]), 50)

    max_rent = request.args.get("max_rent", max_rent_all, type=int)
    max_deposit = request.args.get("max_deposit", max_dep_all, type=int)
    options = [o for o in request.args.getlist("options") if o in OPTION_NAMES]   # 목록 밖 값은 버림
    sort = request.args.get("sort", "rent")

    rows = search_properties(max_deposit, max_rent, options)
    # 정렬은 이미 가져온 결과를 파이썬에서 다시 줄 세운다 (SQL을 다시 보내지 않음)
    if sort == "rating":
        rows.sort(key=lambda r: (r["avg_rating"] is None, -(r["avg_rating"] or 0)))
    elif sort == "recent":
        rows.sort(key=lambda r: r["registered_date"], reverse=True)

    return render_template("search.html", rows=rows, options=options, sort=sort,
                           max_rent=max_rent, max_rent_all=max_rent_all,
                           max_deposit=max_deposit, max_dep_all=max_dep_all)


@app.route("/property/<int:property_id>", methods=["GET", "POST"])
@login_required("임차인")
def property_detail(property_id):
    """매물 상세 + 상담 문의. Streamlit 버전의 상세 창(st.dialog)을 페이지로 바꿨다."""
    detail = get_property_detail(property_id)
    if detail is None:
        abort(404)

    error, content, visit = None, "", ""
    if request.method == "POST":
        content = request.form.get("content", "").strip()
        visit = request.form.get("visit_date", "")
        if detail["deal_status"] != "등록":
            error = "이미 계약된 매물이라 문의할 수 없어요."
        elif not content:
            error = "문의 내용을 입력해 주세요."
        else:
            try:
                # 비워 두면 None → DB에 NULL(방문 없이 상담만). 날짜가 문의일보다 앞이면 chk_inquiry_visit
                visit_date = date.fromisoformat(visit) if visit else None
                add_inquiry(g.user["member_id"], property_id, content, visit_date)
            except ValueError:
                error = "방문 희망일 형식이 올바르지 않아요."
            except psycopg2.Error as e:
                error = friendly_error(e)
            else:
                when = f"{visit_date} 방문 희망으로" if visit_date else "방문 없이 상담으로"
                flash(f"{detail['office_name']}에 {when} 문의를 보냈어요. 중개사가 연락처로 연락드릴 거예요.", "success")
                return redirect(url_for("property_detail", property_id=property_id))

    reviews = get_property_reviews(property_id)
    avg = sum(r["rating"] for r in reviews) / len(reviews) if reviews else None
    return render_template("property.html", p=detail, reviews=reviews, avg=avg,
                           error=error, content=content, visit=visit)


@app.get("/my-reviews")
@login_required("임차인")
def my_reviews():
    me = g.user["member_id"]
    return render_template("my_reviews.html",
                           reviewable=get_reviewable_properties(me), mine=get_my_reviews(me))


@app.post("/my-reviews/write")
@login_required("임차인")
def write_review():
    """리뷰 저장. 화면에는 쓸 수 있는 방만 보여 주지만, 저장 직전에 한 번 더 확인한다 (보완 13)."""
    me = g.user["member_id"]
    property_id = request.form.get("property_id", type=int)
    rating = request.form.get("rating", type=int)
    text = request.form.get("review_text", "").strip()

    if not text:
        flash("후기 내용을 입력해 주세요.", "warning")
    elif property_id is None or not has_moved_in(me, property_id):
        flash("입주한 계약 기록이 있는 방만 리뷰를 쓸 수 있어요.", "error")
    else:
        try:
            add_review(me, property_id, rating, text)   # 평점이 1~5가 아니면 chk_review_rating
        except psycopg2.Error as e:
            flash(friendly_error(e), "error")
        else:
            flash("리뷰를 등록했어요.", "success")
    return redirect(url_for("my_reviews"))


@app.post("/my-reviews/<int:review_id>/delete")
@login_required("임차인")
def remove_review(review_id):
    # WHERE에 내 아이디도 함께 건다. 번호만 바꿔 보내서 남의 리뷰를 지우는 것을 막는다.
    if delete_my_review(review_id, g.user["member_id"]) == 1:
        flash("리뷰를 삭제했어요. 이 방은 다시 '리뷰를 쓸 수 있는 방'에 나타나요.", "success")
    else:
        flash("삭제할 수 없는 리뷰예요.", "error")
    return redirect(url_for("my_reviews"))


# =====================================================================
# 3. 공인중개사: 내 매물 · 매물 등록 · 들어온 문의 · 계약 등록
# =====================================================================
@app.get("/broker/properties")
@login_required("공인중개사")
def broker_properties():
    rows = get_my_properties(g.user["broker_reg_no"])
    open_n = sum(1 for r in rows if r["deal_status"] == "등록")
    return render_template("broker_properties.html", rows=rows, open_n=open_n)


@app.post("/broker/properties/<int:property_id>/relist")
@login_required("공인중개사")
def relist(property_id):
    """계약완료 → 등록. 끝나지 않은 계약이 있으면 DB 조건에 걸려 0행이 바뀐다."""
    if relist_property(property_id, g.user["broker_reg_no"]) == 1:
        flash(f"{property_id}번 매물을 다시 등록했어요. 이제 임차인 검색에 나타나요.", "success")
    else:
        flash("아직 끝나지 않은 계약이 있어서 다시 등록할 수 없어요.", "warning")
    return redirect(url_for("broker_properties"))


@app.route("/broker/register", methods=["GET", "POST"])
@login_required("공인중개사")
def broker_register():
    """매물 등록. 잘못된 입력은 두 겹으로 막는다: 1차 화면(여기서 검사), 2차 DB(CHECK 제약조건)."""
    if request.method == "GET":
        return render_template("broker_register.html", form={"maintenance_fee": "0", "options": []}, errors=[])

    form = {k: request.form.get(k, "").strip() for k in
            ["deposit", "monthly_rent", "maintenance_fee", "zip_code", "base_address", "detail_address", "area"]}
    form["options"] = [o for o in request.form.getlist("options") if o in OPTION_NAMES]

    errors = []
    try:
        deposit, rent, fee = int(form["deposit"]), int(form["monthly_rent"]), int(form["maintenance_fee"] or 0)
        area_value = float(form["area"])
    except ValueError:
        errors.append("보증금·월세·관리비·면적을 숫자로 입력해 주세요.")
    if not (form["zip_code"].isdigit() and len(form["zip_code"]) == 5):
        errors.append("우편번호는 숫자 5자리입니다.")
    if not form["base_address"]:
        errors.append("기본주소를 입력해 주세요.")
    if errors:
        return render_template("broker_register.html", form=form, errors=errors)

    try:
        new_id = register_property(g.user["broker_reg_no"],   # 로그인한 중개사 (화면 입력이 아님)
                                   deposit, rent, area_value, fee,
                                   form["zip_code"], form["base_address"],
                                   form["detail_address"] or None,   # 비우면 NULL
                                   form["options"])
    except psycopg2.Error as e:
        return render_template("broker_register.html", form=form, errors=[friendly_error(e)])

    flash(f"{new_id}번 매물이 등록되었습니다. 임차인의 매물 검색에 바로 나타납니다.", "success")
    return redirect(url_for("broker_register"))


@app.get("/broker/inquiries")
@login_required("공인중개사")
def broker_inquiries():
    rows = get_broker_inquiries(g.user["broker_reg_no"])
    pick = request.args.get("property", type=int)               # 매물별로 걸러 보기
    shown = [r for r in rows if r["property_id"] == pick] if pick else rows
    props = {}
    for r in rows:
        props.setdefault(r["property_id"], f'{r["property_id"]}번 · {r["base_address"]} {r["detail_address"] or ""}')
    upcoming = sum(1 for r in shown if r["visit_date"] and r["visit_date"] >= date.today())
    people = len({r["member_id"] for r in shown})               # 같은 사람이 여러 번 문의해도 한 명
    return render_template("broker_inquiries.html", rows=shown, props=props, pick=pick,
                           upcoming=upcoming, people=people)


@app.route("/broker/contract", methods=["GET", "POST"])
@login_required("공인중개사")
def broker_contract():
    """계약 등록. 계약 저장 + 매물 '계약완료' 변경이 한 트랜잭션으로 실행된다.

    날짜 순서(종료일 > 시작일)는 화면에서 미리 막지 않는다. DB의 CHECK가 거부하고,
    같은 트랜잭션의 거래상태 변경도 함께 취소되는 장면을 보여 주기 위해서다 (테스트 E5).
    """
    broker = g.user["broker_reg_no"]
    open_props = get_my_open_properties(broker)
    src = request.form if request.method == "POST" else request.args

    property_id = src.get("property", type=int)
    if open_props and property_id not in [p["property_id"] for p in open_props]:
        property_id = open_props[0]["property_id"]
    tenant = src.get("tenant", "").strip()
    start = src.get("start_date", date.today().isoformat())
    end = src.get("end_date", (date.today() + timedelta(days=364)).isoformat())

    error = None
    if request.method == "POST":
        member_type = get_member_type(tenant) if tenant else None
        # 저장 전 확인: 계약 상대가 실제 임차인인지 (공인중개사나 없는 아이디는 거부)
        if not tenant:
            error = "임차인 아이디를 입력해 주세요."
        elif member_type is None:
            error = "가입되지 않은 아이디입니다."
        elif member_type != "임차인":
            error = "임차인 회원만 계약할 수 있습니다."
        else:
            try:
                contract_id = register_contract(broker, tenant, property_id,
                                                date.fromisoformat(start), date.fromisoformat(end))
            except ValueError:
                error = "계약 날짜를 골라 주세요."
            except PropertyNotOpen:
                error = "이미 계약된 매물이거나 내 매물이 아닙니다."
            except psycopg2.Error as e:
                # 예: 종료일 ≤ 시작일 → chk_contract_period. 매물 거래상태도 그대로 '등록'
                error = friendly_error(e) + " 계약이 저장되지 않았고, 매물 거래상태도 바뀌지 않았어요."
            else:
                flash(f"{contract_id}번 계약을 등록했어요. {property_id}번 매물은 이제 '계약완료' 상태예요.", "success")
                return redirect(url_for("broker_contract"))

    return render_template("broker_contract.html", open_props=open_props, property_id=property_id,
                           tenant=tenant, start=start, end=end, error=error,
                           inquirers=get_inquirers(property_id) if property_id else [],
                           contracts=get_my_contracts(broker))


if __name__ == "__main__":
    # 내 컴퓨터에서 실행: python app.py → http://127.0.0.1:5000
    app.run(debug=True)
