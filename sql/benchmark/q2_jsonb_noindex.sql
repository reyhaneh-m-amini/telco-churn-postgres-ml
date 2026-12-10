-- Q2 JSONB (no index): same lookup but filtering on a field INSIDE the document.
-- There is no index on doc->>'customer_id', so PostgreSQL must scan every document.
SELECT doc FROM customer_documents WHERE doc->>'customer_id' = '7590-VHVEG';
