-- Reference routing + effective date contract match. Row ordering makes
-- duplicates deterministic; an ambiguous contract is never silently selected.
WITH matched AS (
  SELECT i.*, r.rate_zone,
         COUNT(c.contract_id) AS contract_count,
         MIN(c.contract_id) AS contract_id,
         MIN(c.unit_rate_micros) AS contractual_rate_micros
  FROM invoice_lines AS i
  LEFT JOIN route_reference AS r ON r.route_code=i.route_code
  LEFT JOIN contracts AS c ON c.vendor=i.vendor AND c.service=i.service
      AND c.rate_zone=r.rate_zone AND i.service_date>=c.effective_from
      AND i.service_date<c.effective_to
  GROUP BY i.line_id
), computed AS (
  SELECT *,
      ROW_NUMBER() OVER(PARTITION BY vendor,charge_ref ORDER BY line_id) AS duplicate_rank,
      CASE WHEN contract_count=1 THEN (contractual_rate_micros*units + 5000)/10000 END AS expected_cents
  FROM matched
), classified AS (
  SELECT *,
      billed_cents-expected_cents AS variance_cents,
      CASE
        WHEN duplicate_rank>1 THEN 'DUPLICATE'
        WHEN rate_zone IS NULL THEN 'MISSING_ROUTE'
        WHEN contract_count=0 THEN 'MISSING_CONTRACT'
        WHEN contract_count>1 THEN 'AMBIGUOUS_CONTRACT'
        WHEN billed_cents-expected_cents>:tolerance THEN 'OVERBILL'
        WHEN expected_cents-billed_cents>:tolerance THEN 'UNDERBILL'
        WHEN units>=:volume_threshold THEN 'VOLUME_OUTLIER'
        ELSE 'OK'
      END AS finding
  FROM computed
)
SELECT line_id,vendor,invoice_no,charge_ref,service,route_code,service_date,units,
       billed_cents,rate_zone,contract_count,
       CASE WHEN contract_count=1 THEN contract_id END AS contract_id,
       CASE WHEN contract_count=1 THEN contractual_rate_micros END AS contractual_rate_micros,
       expected_cents,variance_cents,finding,expected_label,
       CASE WHEN finding='DUPLICATE' THEN billed_cents
            WHEN finding='OVERBILL' THEN variance_cents ELSE 0 END AS potential_recovery_cents
FROM classified
ORDER BY line_id;
