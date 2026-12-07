-- =====================================================================
-- 캠퍼스 하우스 (대학가 원룸 중개 및 거주 리뷰 플랫폼)
-- schema.sql : 테이블 생성 스크립트 (PostgreSQL 16)
--
-- 실행 순서
--   1. 기존 테이블 삭제 (다시 실행할 수 있도록)
--   2. CREATE TABLE     : 기본키, NOT NULL, DEFAULT, CHECK, UNIQUE
--   3. ALTER TABLE      : 외래키와 삭제 정책 (4단계 2.2)
--   4. CREATE INDEX     : 추가 인덱스 6개 (4단계 1)
--   5. login_session    : 로그인 유지용 세션 테이블 (Flask 버전, sql/login_session.sql과 같음)
--
-- 괄호 안의 "보완 n"은 요구사항 명세서의 보완 요구사항 번호이다.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. 기존 테이블 삭제
--    CASCADE: 이 테이블을 참조하는 외래키 제약도 함께 지운다.
-- ---------------------------------------------------------------------
DROP TABLE IF EXISTS login_session   CASCADE;
DROP TABLE IF EXISTS review          CASCADE;
DROP TABLE IF EXISTS contract        CASCADE;
DROP TABLE IF EXISTS inquiry         CASCADE;
DROP TABLE IF EXISTS property_option CASCADE;
DROP TABLE IF EXISTS property        CASCADE;
DROP TABLE IF EXISTS broker          CASCADE;
DROP TABLE IF EXISTS member          CASCADE;


-- ---------------------------------------------------------------------
-- 2. 테이블 생성
-- ---------------------------------------------------------------------

-- 회원
CREATE TABLE member (
    member_id      VARCHAR(20)   NOT NULL,
    password_hash  CHAR(60)      NOT NULL,                 -- bcrypt 해시 (항상 60자)
    name           VARCHAR(30)   NOT NULL,
    phone          VARCHAR(13)   NOT NULL,
    email          VARCHAR(100)  NOT NULL,
    member_type    VARCHAR(10)   NOT NULL,

    CONSTRAINT pk_member          PRIMARY KEY (member_id),
    CONSTRAINT uq_member_email    UNIQUE (email),                                    -- 보완 11
    CONSTRAINT chk_member_type    CHECK (member_type IN ('임차인', '공인중개사')),   -- 보완 9
    CONSTRAINT chk_member_phone   CHECK (phone ~ '^010-[0-9]{4}-[0-9]{4}$')
);

-- 공인중개사 (회원과 1:1)
CREATE TABLE broker (
    broker_reg_no    VARCHAR(20)   NOT NULL,               -- 보완 10
    member_id        VARCHAR(20)   NOT NULL,
    office_name      VARCHAR(50)   NOT NULL,
    office_location  VARCHAR(200)  NOT NULL,

    CONSTRAINT pk_broker          PRIMARY KEY (broker_reg_no),
    CONSTRAINT uq_broker_member   UNIQUE (member_id)       -- 한 회원은 공인중개사 하나만 (1:1)
);

-- 매물
CREATE TABLE property (
    property_id      INTEGER       GENERATED ALWAYS AS IDENTITY,
    broker_reg_no    VARCHAR(20)   NOT NULL,
    deposit          INTEGER       NOT NULL,               -- 단위: 만원
    monthly_rent     INTEGER       NOT NULL,               -- 단위: 만원
    area             NUMERIC(5,2)  NOT NULL,               -- 단위: ㎡
    maintenance_fee  INTEGER       NOT NULL DEFAULT 0,     -- 단위: 만원
    zip_code         CHAR(5)       NOT NULL,
    base_address     VARCHAR(200)  NOT NULL,
    detail_address   VARCHAR(100),                         -- NULL 허용
    registered_date  DATE          NOT NULL DEFAULT CURRENT_DATE,   -- 보완 20
    deal_status      VARCHAR(10)   NOT NULL DEFAULT '등록',

    CONSTRAINT pk_property           PRIMARY KEY (property_id),
    CONSTRAINT chk_property_amount   CHECK (deposit >= 0 AND monthly_rent >= 0
                                            AND area >= 0 AND maintenance_fee >= 0),   -- 보완 19
    CONSTRAINT chk_property_zip      CHECK (zip_code ~ '^[0-9]{5}$'),
    CONSTRAINT chk_property_status   CHECK (deal_status IN ('등록', '계약완료'))       -- 보완 17
);

-- 매물옵션 (다중값 속성 → 별도 테이블)
CREATE TABLE property_option (
    property_id   INTEGER      NOT NULL,
    option_name   VARCHAR(10)  NOT NULL,

    CONSTRAINT pk_property_option  PRIMARY KEY (property_id, option_name),
    CONSTRAINT chk_option_name     CHECK (option_name IN ('세탁기', '에어컨', '냉장고', '전자레인지',
                                                          '인덕션', '책상', '침대', '옷장'))   -- 보완 18
);

-- 문의 (회원–매물 n:m)
CREATE TABLE inquiry (
    inquiry_id    INTEGER       GENERATED ALWAYS AS IDENTITY,   -- 보완 16
    member_id     VARCHAR(20)   NOT NULL,
    property_id   INTEGER       NOT NULL,
    inquiry_date  DATE          NOT NULL DEFAULT CURRENT_DATE,  -- 보완 20
    content       VARCHAR(500)  NOT NULL,
    visit_date    DATE,                                         -- NULL 허용 (방문 없이 상담만)

    CONSTRAINT pk_inquiry          PRIMARY KEY (inquiry_id),
    CONSTRAINT chk_inquiry_visit   CHECK (visit_date >= inquiry_date)   -- 보완 21, NULL이면 통과
);

-- 계약 (회원–매물 n:m)
CREATE TABLE contract (
    contract_id   INTEGER      GENERATED ALWAYS AS IDENTITY,    -- 보완 23
    member_id     VARCHAR(20)  NOT NULL,                        -- 보완 22
    property_id   INTEGER      NOT NULL,                        -- 보완 22
    start_date    DATE         NOT NULL,
    end_date      DATE         NOT NULL,

    CONSTRAINT pk_contract           PRIMARY KEY (contract_id),
    CONSTRAINT chk_contract_period   CHECK (end_date > start_date)     -- 보완 24
);

-- 리뷰
CREATE TABLE review (
    review_id     INTEGER        GENERATED ALWAYS AS IDENTITY,
    member_id     VARCHAR(20)    NOT NULL,
    property_id   INTEGER        NOT NULL,                      -- 보완 12
    rating        SMALLINT       NOT NULL,
    review_text   VARCHAR(1000)  NOT NULL,
    created_date  DATE           NOT NULL DEFAULT CURRENT_DATE, -- 보완 20

    CONSTRAINT pk_review                  PRIMARY KEY (review_id),
    CONSTRAINT chk_review_rating          CHECK (rating BETWEEN 1 AND 5),   -- 보완 15
    CONSTRAINT uq_review_member_property  UNIQUE (member_id, property_id)   -- 보완 14
);


-- ---------------------------------------------------------------------
-- 3. 외래키와 삭제 정책
--    RESTRICT : 참조하는 행이 있으면 삭제를 막는다.
--    CASCADE  : 참조하는 행도 함께 삭제한다.
-- ---------------------------------------------------------------------
ALTER TABLE broker
    ADD CONSTRAINT fk_broker_member
    FOREIGN KEY (member_id) REFERENCES member (member_id) ON DELETE RESTRICT;

ALTER TABLE property
    ADD CONSTRAINT fk_property_broker
    FOREIGN KEY (broker_reg_no) REFERENCES broker (broker_reg_no) ON DELETE RESTRICT;

ALTER TABLE property_option
    ADD CONSTRAINT fk_option_property
    FOREIGN KEY (property_id) REFERENCES property (property_id) ON DELETE CASCADE;

ALTER TABLE inquiry
    ADD CONSTRAINT fk_inquiry_member
    FOREIGN KEY (member_id) REFERENCES member (member_id) ON DELETE CASCADE,
    ADD CONSTRAINT fk_inquiry_property
    FOREIGN KEY (property_id) REFERENCES property (property_id) ON DELETE CASCADE;

ALTER TABLE contract
    ADD CONSTRAINT fk_contract_member
    FOREIGN KEY (member_id) REFERENCES member (member_id) ON DELETE RESTRICT,
    ADD CONSTRAINT fk_contract_property
    FOREIGN KEY (property_id) REFERENCES property (property_id) ON DELETE RESTRICT;

ALTER TABLE review
    ADD CONSTRAINT fk_review_member
    FOREIGN KEY (member_id) REFERENCES member (member_id) ON DELETE CASCADE,
    ADD CONSTRAINT fk_review_property
    FOREIGN KEY (property_id) REFERENCES property (property_id) ON DELETE CASCADE;


-- ---------------------------------------------------------------------
-- 4. 추가 인덱스 (기본키·UNIQUE 인덱스는 자동 생성되므로 제외)
-- ---------------------------------------------------------------------
CREATE INDEX idx_property_broker          ON property (broker_reg_no);              -- 내 매물 목록
CREATE INDEX idx_property_search          ON property (deal_status, monthly_rent);  -- 매물 검색
CREATE INDEX idx_option_name              ON property_option (option_name);         -- 옵션 검색
CREATE INDEX idx_inquiry_property         ON inquiry (property_id);                 -- 내 매물 문의 확인
CREATE INDEX idx_contract_member_property ON contract (member_id, property_id);     -- 리뷰 전 계약 확인
CREATE INDEX idx_review_property          ON review (property_id);                  -- 매물별 리뷰·평점


-- ---------------------------------------------------------------------
-- 5. 로그인 유지용 세션 테이블 (Flask 버전에서 사용)
--    쿠키에는 무작위 토큰 원본, 이 테이블에는 SHA-256 해시만 저장한다.
-- ---------------------------------------------------------------------
CREATE TABLE login_session (
    token_hash  CHAR(64)     NOT NULL,
    member_id   VARCHAR(20)  NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    expires_at  TIMESTAMPTZ  NOT NULL,
    CONSTRAINT pk_login_session        PRIMARY KEY (token_hash),
    CONSTRAINT chk_login_session_time  CHECK (expires_at > created_at),
    CONSTRAINT fk_login_session_member FOREIGN KEY (member_id)
        REFERENCES member (member_id) ON DELETE CASCADE
);
CREATE INDEX idx_login_session_member ON login_session (member_id);
