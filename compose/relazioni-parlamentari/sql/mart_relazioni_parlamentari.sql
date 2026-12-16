-- Relazioni parlamentari canoniche per legal-graph.
--
-- Una riga per (relation, source_id, target_id): le aggregazioni per coppia
-- (primo firmatario, ruolo, evidenza) vivono qui, come le chiavi namespaced.
-- Colonne: source_year/target_year solo dove esiste un anno (altrimenti NULL,
-- H2: la legislatura non è un anno); `legislatura` è il dato separato per le
-- relazioni procedurali.

WITH sen_firmatari AS (
    SELECT
        CASE
            WHEN f.senatore_id IS NOT NULL
                THEN 'senatore:' || CAST(f.senatore_id AS VARCHAR)
            ELSE 'deputato:' || regexp_extract(
                f.deputato_url, '/([a-z]?)([0-9]+)_[0-9]+$', 2
            )
        END AS source_id,
        'firmatario' AS relation,
        'senato:' || CAST(f.ddl_id AS VARCHAR) AS target_id,
        MAX(CASE WHEN COALESCE(f.primo_firmatario, FALSE) THEN 2 ELSE 1 END) AS weight,
        NULL::INTEGER AS source_year,
        NULL::INTEGER AS target_year,
        NULL::INTEGER AS legislatura,
        CASE
            WHEN BOOL_OR(COALESCE(f.primo_firmatario, FALSE)) THEN 'primo_firmatario'
            WHEN BOOL_OR(f.senatore_id IS NULL) THEN 'firmatario_deputato'
            ELSE 'firmatario'
        END AS evidence
    FROM read_parquet({support.senato_firmatari.clean}, union_by_name = true) f
    WHERE f.ddl_id IS NOT NULL
      AND f.data_ritiro_firma IS NULL
      AND (
          f.senatore_id IS NOT NULL
          OR (NULLIF(f.deputato_url, '') IS NOT NULL
              AND regexp_matches(f.deputato_url, '/([a-z]?)([0-9]+)_[0-9]+$'))
      )
    GROUP BY 1, 2, 3
),

camera_firmatari AS (
    SELECT
        'deputato:' || CAST(f.persona_id AS VARCHAR) AS source_id,
        'firmatario' AS relation,
        'camera:' || CAST(f.legislatura AS VARCHAR) || ':' || CAST(f.atto_id AS VARCHAR) AS target_id,
        1 AS weight,
        NULL::INTEGER AS source_year,
        NULL::INTEGER AS target_year,
        CAST(f.legislatura AS INTEGER) AS legislatura,
        MIN(LEFT(COALESCE(f.ruolo, ''), 200)) AS evidence
    FROM read_parquet({support.camera_firmatari.clean}, union_by_name = true) f
    WHERE f.persona_id IS NOT NULL
      AND f.atto_id IS NOT NULL
    GROUP BY 1, 2, 3, 4, 5, 6, 7
),

sen_relatori AS (
    SELECT
        'senatore:' || CAST(r.senatore_id AS VARCHAR) AS source_id,
        'relatore' AS relation,
        'senato:' || CAST(r.ddl_id AS VARCHAR) AS target_id,
        1 AS weight,
        NULL::INTEGER AS source_year,
        NULL::INTEGER AS target_year,
        NULL::INTEGER AS legislatura,
        MIN(LEFT(COALESCE(r.relatore_label, ''), 200)) AS evidence
    FROM read_parquet({support.senato_relatori.clean}, union_by_name = true) r
    WHERE r.senatore_id IS NOT NULL
      AND r.ddl_id IS NOT NULL
    GROUP BY 1, 2, 3
),

camera_relatori AS (
    SELECT
        'deputato:' || CAST(r.deputato_id AS VARCHAR) AS source_id,
        'relatore' AS relation,
        'camera:' || split_part(r.atto_id_leg, '_', 1)
            || ':' || split_part(r.atto_id_leg, '_', 2) AS target_id,
        1 AS weight,
        MIN(CAST(YEAR(r.data) AS INTEGER)) AS source_year,
        NULL::INTEGER AS target_year,
        MAX(CAST(r.legislatura AS INTEGER)) AS legislatura,
        MIN(LEFT(COALESCE(r.tipo, ''), 120)) AS evidence
    FROM read_parquet({support.camera_relatori.clean}, union_by_name = true) r
    WHERE r.deputato_id IS NOT NULL
      AND regexp_matches(r.atto_id_leg, '^[0-9]+_[0-9]+$')
    GROUP BY 1, 2, 3
),

vota_senato AS (
    SELECT
        'votazione:' || v.votazione_id AS source_id,
        'vota' AS relation,
        'senato:' || CAST(v.ddl_id AS VARCHAR) AS target_id,
        1 AS weight,
        NULL::INTEGER AS source_year,
        NULL::INTEGER AS target_year,
        TRY_CAST(v.legislatura AS INTEGER) AS legislatura,
        COALESCE(v.esito, '') || ' | ' || COALESCE(v.tipo_votazione, '') AS evidence
    FROM read_parquet({support.senato_votazioni_oggetto.clean}, union_by_name = true) v
    WHERE NULLIF(v.votazione_id, '') IS NOT NULL
      AND v.ddl_id IS NOT NULL
)

SELECT
    relation, source_id, target_id, weight, evidence,
    source_year, target_year, legislatura
FROM (
    SELECT * FROM sen_firmatari
    UNION ALL
    SELECT * FROM camera_firmatari
    UNION ALL
    SELECT * FROM sen_relatori
    UNION ALL
    SELECT * FROM camera_relatori
    UNION ALL
    SELECT * FROM vota_senato
) r
ORDER BY relation, source_id, target_id
