-- Nodi votazione Senato: una riga per votazione (clean già deduplicato).
-- Sostituisce la lettura del clean `senato_votazioni_oggetto` in legal-graph.
SELECT
    votazione_id,
    votazione_uri,
    esito,
    tipo_votazione,
    TRY_CAST(legislatura AS INTEGER) AS legislatura
FROM read_parquet({support.senato_votazioni_oggetto.clean}, union_by_name = true)
WHERE NULLIF(votazione_id, '') IS NOT NULL
ORDER BY votazione_id
