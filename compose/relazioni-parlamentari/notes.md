# relazioni_parlamentari — note di contratto

Compose mart-oriented per **legal-graph**: relazioni parlamentari canoniche già
con identificativi namespaced e nodi votazione, senza parsing di URL/URI né
split di chiavi a valle.

## Fonte

- Support `external` dai clean di `open-politica`: `senato_relatori` e
  `senato_votazioni_oggetto` (file 2026), `senato_firmatari` e
  `camera_firmatari` (Leg13-19), `camera_relatori` (Leg16-19).
- Chiavi canoniche: `senatore:{id}`, `deputato:{persona_id}`,
  `senato:{id_ddl}`, `camera:{legislatura}:{id_ddl}`, `votazione:{id}`.

## Struttura

- Mart: `mart_relazioni_parlamentari` (569.493 righe, 8 colonne),
  `mart_votazioni_senato` (29.460 righe, 5 colonne).
- `mart_relazioni_parlamentari`: `firmatario` 521.757, `vota` 29.460,
  `relatore` 18.276; una riga per `(relation, source_id, target_id)`.
- `mart_votazioni_senato`: una riga per votazione Senato con `votazione_uri`,
  `esito`, `tipo_votazione`, `legislatura`.

## Grano e chiave

- `mart_relazioni_parlamentari`: chiave `[relation, source_id, target_id]`
  (0 duplicati); `weight` e `evidence` sono aggregati per terna.
- `mart_votazioni_senato`: chiave `[votazione_id]` (0 duplicati).

## Qualità

- Nessun null su `relation`, `source_id`, `target_id`, `weight` né sulle
  colonne di `mart_votazioni_senato`.
- Firme ritirate (`data_ritiro_firma` non NULL), soggetti senza identificativo
  e URI Camera/Senato non parsabili sono esclusi dal mart (non producono
  relazioni canoniche).

## Cautele

- I support multi-legislatura coprono Leg13-19 (`camera_relatori` Leg16-19);
  `senato_relatori` e `senato_votazioni_oggetto` sono snapshot 2026.
- Le relazioni sono derivate dai clean open-politica: non rappresentano un
  fatto giuridico verificato, solo il collegamento parlamentare registrato.
