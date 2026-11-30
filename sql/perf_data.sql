-- =====================================================================
-- 캠퍼스 하우스 perf_data.sql : 인덱스 성능 측정용 대량 데이터 (PostgreSQL 16)
--
-- * 시연용 DB와 섞이지 않게 "별도 데이터베이스"에서 실행한다.
--   순서: 새 DB 생성 → schema.sql → perf_data.sql → perf_test.sql
-- * generate_series(1, N)은 1부터 N까지 숫자 N개를 만들어 주는 함수다.
--   이 숫자를 아이디·주소·금액으로 바꿔서 한 번에 N행을 넣는다.
-- * random()은 실행할 때마다 값이 달라지므로, setseed로 고정해 매번 같은 데이터가 나오게 한다.
-- * 비밀번호는 모두 1234(bcrypt 해시 하나를 같이 쓴다).
-- =====================================================================

BEGIN;
SELECT setseed(0.42);

-- 공인중개사 50명 -----------------------------------------------------
INSERT INTO member (member_id, password_hash, name, phone, email, member_type)
SELECT 'pb' || g, '$2b$10$SdXFMkZtjjroQSjCHsDtxuoJKh25FLwRktZzCG.5EXV0bEFQgw3mW', '중개사' || g,
       format('010-9%s-%s', lpad((g / 10000)::text, 3, '0'), lpad((g % 10000)::text, 4, '0')),
       'pb' || g || '@example.com', '공인중개사'
FROM generate_series(1, 50) AS g;

INSERT INTO broker (broker_reg_no, member_id, office_name, office_location)
SELECT '99999-2026-' || lpad(g::text, 5, '0'), 'pb' || g, '테스트공인중개사' || g, '부산 금정구 테스트동 ' || g
FROM generate_series(1, 50) AS g;

-- 임차인 20,000명 -----------------------------------------------------
INSERT INTO member (member_id, password_hash, name, phone, email, member_type)
SELECT 'pt' || g, '$2b$10$SdXFMkZtjjroQSjCHsDtxuoJKh25FLwRktZzCG.5EXV0bEFQgw3mW', '학생' || g,
       format('010-8%s-%s', lpad((g / 10000)::text, 3, '0'), lpad((g % 10000)::text, 4, '0')),
       'pt' || g || '@example.com', '임차인'
FROM generate_series(1, 20000) AS g;

-- 매물 50,000개 (중개사 50명이 1,000개씩) -----------------------------
INSERT INTO property (broker_reg_no, deposit, monthly_rent, area, maintenance_fee,
                      zip_code, base_address, detail_address, registered_date)
SELECT '99999-2026-' || lpad((g % 50 + 1)::text, 5, '0'),
       100 + floor(random() * 20)::int * 50,          -- 보증금 100~1050만원
       30 + floor(random() * 41)::int,                -- 월세 30~70만원
       round((13 + random() * 22)::numeric, 2),       -- 면적 13~35㎡
       3 + floor(random() * 10)::int,                 -- 관리비 3~12만원
       '462' || lpad((g % 100)::text, 2, '0'),
       '부산 금정구 테스트동 ' || g, (g % 5 + 1) || '0' || (g % 9 + 1) || '호',
       DATE '2020-01-01' + floor(random() * 2500)::int
FROM generate_series(1, 50000) AS g;

-- 매물옵션: 매물마다 8개 옵션을 각각 40% 확률로 --------------------------
INSERT INTO property_option (property_id, option_name)
SELECT p.property_id, o
FROM property p
CROSS JOIN unnest(ARRAY['세탁기','에어컨','냉장고','전자레인지','인덕션','책상','침대','옷장']) AS o
WHERE random() < 0.4;

-- 계약 100,000건 -------------------------------------------------------
INSERT INTO contract (member_id, property_id, start_date, end_date)
SELECT 'pt' || (1 + floor(random() * 20000)::int),
       1 + floor(random() * 50000)::int,
       s, s + 364
FROM (SELECT DATE '2020-03-01' + floor(random() * 2400)::int AS s
      FROM generate_series(1, 100000)) AS t;

-- 지금 계약 중인 매물만 '계약완료'로 (보완 25와 같은 상태로 맞춤)
UPDATE property p
SET deal_status = '계약완료'
WHERE EXISTS (SELECT 1 FROM contract c
              WHERE c.property_id = p.property_id
                AND DATE '2026-11-26' BETWEEN c.start_date AND c.end_date);

-- 리뷰: 계약 기록에서만 만든다 (보완 13). 같은 (회원, 매물)은 하나만 (보완 14)
INSERT INTO review (member_id, property_id, rating, review_text, created_date)
SELECT DISTINCT ON (member_id, property_id)
       member_id, property_id, 1 + floor(random() * 5)::int, '성능 테스트용 리뷰', end_date
FROM contract
WHERE random() < 0.6;

-- 문의 100,000건 -------------------------------------------------------
INSERT INTO inquiry (member_id, property_id, inquiry_date, content, visit_date)
SELECT 'pt' || (1 + floor(random() * 20000)::int),
       1 + floor(random() * 50000)::int,
       d, '성능 테스트용 문의',
       CASE WHEN random() < 0.5 THEN NULL ELSE d + 3 END
FROM (SELECT DATE '2025-01-01' + floor(random() * 690)::int AS d
      FROM generate_series(1, 100000)) AS t;

COMMIT;

-- 통계 정보 갱신: 쿼리 계획기가 테이블 크기를 정확히 알게 한다
ANALYZE;
