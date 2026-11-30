-- =====================================================================
-- 캠퍼스 하우스 perf_test.sql : 인덱스 전후 실행 시간 비교
-- perf_data.sql을 넣은 DB에서 실행한다.
-- EXPLAIN ANALYZE = 쿼리를 실제로 실행하고, 어떤 방법으로 찾았는지와 걸린 시간을 보여준다.
--   Seq Scan   : 테이블을 처음부터 끝까지 다 읽음
--   Index Scan / Bitmap Index Scan : 인덱스로 바로 찾아감
-- =====================================================================

-- [1단계] 추가 인덱스를 지운 상태에서 측정 -----------------------------
DROP INDEX IF EXISTS idx_property_broker, idx_property_search, idx_option_name,
                     idx_inquiry_property, idx_contract_member_property, idx_review_property;
ANALYZE;

SELECT '===== 인덱스 없음 =====' AS 측정;
SELECT 'Q1 중개사의 내 매물 목록' AS 측정;
EXPLAIN ANALYZE SELECT * FROM property WHERE broker_reg_no = '99999-2026-00007';
SELECT 'Q2 매물 검색 (등록 상태, 월세 40~41만원)' AS 측정;
EXPLAIN ANALYZE SELECT * FROM property WHERE deal_status = '등록' AND monthly_rent BETWEEN 40 AND 41;
SELECT 'Q3 옵션 검색 (인덕션 있는 매물)' AS 측정;
EXPLAIN ANALYZE SELECT property_id FROM property_option WHERE option_name = '인덕션';
SELECT 'Q4 내 매물 문의 확인' AS 측정;
EXPLAIN ANALYZE SELECT * FROM inquiry WHERE property_id = 12345;
SELECT 'Q5 리뷰 쓰기 전 계약 확인' AS 측정;
EXPLAIN ANALYZE SELECT 1 FROM contract WHERE member_id = 'pt777' AND property_id = 4321;
SELECT 'Q6 매물 상세의 평균 평점' AS 측정;
EXPLAIN ANALYZE SELECT AVG(rating) FROM review WHERE property_id = 2468;

-- [2단계] 4단계에서 설계한 인덱스를 만들고 다시 측정 --------------------
CREATE INDEX idx_property_broker          ON property (broker_reg_no);
CREATE INDEX idx_property_search          ON property (deal_status, monthly_rent);
CREATE INDEX idx_option_name              ON property_option (option_name);
CREATE INDEX idx_inquiry_property         ON inquiry (property_id);
CREATE INDEX idx_contract_member_property ON contract (member_id, property_id);
CREATE INDEX idx_review_property          ON review (property_id);
ANALYZE;

SELECT '===== 인덱스 있음 =====' AS 측정;
SELECT 'Q1 중개사의 내 매물 목록' AS 측정;
EXPLAIN ANALYZE SELECT * FROM property WHERE broker_reg_no = '99999-2026-00007';
SELECT 'Q2 매물 검색 (등록 상태, 월세 40~41만원)' AS 측정;
EXPLAIN ANALYZE SELECT * FROM property WHERE deal_status = '등록' AND monthly_rent BETWEEN 40 AND 41;
SELECT 'Q3 옵션 검색 (인덕션 있는 매물)' AS 측정;
EXPLAIN ANALYZE SELECT property_id FROM property_option WHERE option_name = '인덕션';
SELECT 'Q4 내 매물 문의 확인' AS 측정;
EXPLAIN ANALYZE SELECT * FROM inquiry WHERE property_id = 12345;
SELECT 'Q5 리뷰 쓰기 전 계약 확인' AS 측정;
EXPLAIN ANALYZE SELECT 1 FROM contract WHERE member_id = 'pt777' AND property_id = 4321;
SELECT 'Q6 매물 상세의 평균 평점' AS 측정;
EXPLAIN ANALYZE SELECT AVG(rating) FROM review WHERE property_id = 2468;
