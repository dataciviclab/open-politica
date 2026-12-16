-- Fase DDL → atto Senato: contratto minimo per il bridge `emendamento`
-- (senato-akn `fase + legislatura` → atto) senza leggere in legal-graph le
-- 7 partizioni clean di `senato_ddl`.
--
-- `fase` nel clean contiene anche rumore (`ordinaria`, date, `C`/`S` senza
-- numero): si tengono solo le fasi con la forma S.NNN / C.NNN (con eventuale
-- suffisso `-BIS`/`-TER`/`/I`…, case-insensitive), normalizzate in maiuscolo.
-- Una riga per (legislatura, fase, id_ddl).
SELECT DISTINCT
    CAST(legislatura AS INTEGER) AS legislatura,
    UPPER(TRIM(CAST(fase AS VARCHAR))) AS fase,
    CAST(id_ddl AS BIGINT) AS id_ddl,
    'senato:' || CAST(CAST(id_ddl AS BIGINT) AS VARCHAR) AS atto_id
FROM read_parquet({support.senato_ddl.clean}, union_by_name = true)
WHERE id_ddl IS NOT NULL
  AND regexp_matches(
        UPPER(TRIM(COALESCE(CAST(fase AS VARCHAR), ''))),
        '^[SC]\.[0-9]+(?:[-/][A-Z0-9][A-Z0-9 /-]*)?$'
      )
ORDER BY legislatura, fase, id_ddl
