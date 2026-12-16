-- mart_leggi_costituzionali.sql — leggi costituzionali Camera (contratto slim)
--
-- Sostituisce, per il bridge DDL→revisioni costituzionali, la lettura delle 7
-- partizioni clean di `camera_leggi` (~3.164 leggi, di cui 49 costituzionali).
-- Una riga per `legge_camera` (PK), con le chiavi URN/data e il collegamento
-- DDL Camera (`ddl_numero` qualificato per legislatura) già esposti.

SELECT
    legge_camera,
    id_legge,
    titolo,
    tipo,
    data_promulgazione,
    legislatura,
    anno,
    urn_normattiva,
    gu_pubblicazione,
    ddl_numero,
    legge_key_full,
    legge_key_year
FROM read_parquet({support.camera_leggi.clean}, union_by_name = true)
WHERE UPPER(COALESCE(tipo, '')) = 'COSTITUZIONALE'
   OR urn_normattiva LIKE '%legge.costituzionale%'
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY legge_camera
    ORDER BY
        CASE WHEN NULLIF(urn_normattiva, '') IS NOT NULL THEN 0 ELSE 1 END,
        data_promulgazione DESC NULLS LAST
) = 1
ORDER BY legge_camera
