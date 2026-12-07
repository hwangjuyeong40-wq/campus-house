-- =====================================================================
-- login_session.sql : 로그인 유지용 세션 테이블 (Flask 버전에서 사용)
--
-- Neon에 이 파일만 실행하면 된다. 기존 테이블·데이터는 건드리지 않는다.
-- (IF NOT EXISTS라서 두 번 실행해도 오류가 나지 않는다)
--
-- 쿠키에는 무작위 토큰 원본이, 이 테이블에는 그 토큰의 SHA-256 해시가 들어간다.
-- DB가 유출되어도 해시로는 쿠키를 만들 수 없다 (비밀번호를 bcrypt로 저장하는 것과 같은 이유).
-- =====================================================================
CREATE TABLE IF NOT EXISTS login_session (
    token_hash  CHAR(64)     NOT NULL,                -- SHA-256 해시 (16진수 64자)
    member_id   VARCHAR(20)  NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    expires_at  TIMESTAMPTZ  NOT NULL,                -- 만료 판단은 브라우저가 아니라 DB가 한다
    CONSTRAINT pk_login_session        PRIMARY KEY (token_hash),
    CONSTRAINT chk_login_session_time  CHECK (expires_at > created_at),
    CONSTRAINT fk_login_session_member FOREIGN KEY (member_id)
        REFERENCES member (member_id) ON DELETE CASCADE  -- 회원이 없어지면 로그인도 의미가 없다
);

-- 한 회원의 세션을 찾을 때 (예: 그 회원의 모든 기기에서 로그아웃)
CREATE INDEX IF NOT EXISTS idx_login_session_member ON login_session (member_id);
