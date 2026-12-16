"""Contratto compose legal-graph: `mart_fasi_ddl` e relazioni parlamentari.

marker: regression — il contract SQL deve produrre chiavi namespaced, una
riga per terna e filtrare il rumore (fase non valida, firme ritirate, URI
non parsabili) senza che legal-graph lo ricostruisca.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pytest
import yaml

pytestmark = pytest.mark.regression

REPO_ROOT = Path(__file__).resolve().parent.parent
ATTI_YML = REPO_ROOT / "compose" / "atti" / "dataset.yml"
FASI_SQL = REPO_ROOT / "compose" / "atti" / "sql" / "mart_fasi_ddl.sql"
REL_YML = REPO_ROOT / "compose" / "relazioni-parlamentari" / "dataset.yml"
REL_SQL = REPO_ROOT / "compose" / "relazioni-parlamentari" / "sql" / "mart_relazioni_parlamentari.sql"
VOTI_SQL = REPO_ROOT / "compose" / "relazioni-parlamentari" / "sql" / "mart_votazioni_senato.sql"


def _yml(path: Path) -> dict:
    return yaml.safe_load(path.read_text("utf-8"))


def _copy(con: duckdb.DuckDBPyConnection, path: Path, sql: str, params: list) -> None:
    con.execute(f"COPY ({sql}) TO '{path}' (FORMAT PARQUET)", params)


def _render(sql_path: Path, mapping: dict[str, Path]) -> str:
    sql = sql_path.read_text("utf-8")
    for name, path in mapping.items():
        sql = sql.replace(f"{{support.{name}.clean}}", f"['{path}']")
    return sql


def test_config_atti_dichiara_mart_fasi():
    cfg = _yml(ATTI_YML)
    tables = [t["name"] for t in cfg["mart"]["tables"]]
    assert "mart_fasi_ddl" in tables
    assert "mart_leggi_costituzionali" in tables
    assert {
        "mart_atti", "mart_dl", "mart_dl_anno", "mart_fasi_ddl",
        "mart_leggi_costituzionali",
    } <= set(cfg["mart"]["required_tables"])
    rules = cfg["mart"]["validate"]["table_rules"]["mart_fasi_ddl"]
    assert rules["primary_key"] == ["legislatura", "fase", "id_ddl"]


def test_config_relazioni_parlamentari_support_e_pk():
    cfg = _yml(REL_YML)
    support = {s["name"]: s for s in cfg["support"] if isinstance(s, dict)}
    assert set(support) == {
        "senato_relatori",
        "senato_firmatari",
        "camera_firmatari",
        "camera_relatori",
        "senato_votazioni_oggetto",
    }
    assert support["senato_firmatari"]["years"] == [13, 14, 15, 16, 17, 18, 19]
    assert support["camera_relatori"]["years"] == [16, 17, 18, 19]
    rules = cfg["mart"]["validate"]["table_rules"]
    assert rules["mart_relazioni_parlamentari"]["primary_key"] == [
        "relation",
        "source_id",
        "target_id",
    ]
    assert rules["mart_votazioni_senato"]["primary_key"] == ["votazione_id"]


def test_mart_fasi_ddl_filtra_rumore_e_unique(tmp_path):
    clean = tmp_path / "senato_ddl.parquet"
    con = duckdb.connect()
    _copy(
        con,
        clean,
        """SELECT * FROM (VALUES
            (19, 'S.100', 100),
            (19, 'S.1545-BIS', 101),
            (19, 'C.70', 102),
            (19, 'S.100', 100),
            (19, 'ordinaria', 103),
            (19, 'C', 104),
            (19, '2007-11-14', 105),
            (18, 'S.100', 106),
            (19, 'S.926-bis', 107),
            (19, 'C.1603-bis', 108),
            (19, 'S.1689/I', 109),
            (19, 'C.4127-BIS/I', 110),
            (19, 'S.1184-bis-B', 111)
        ) t(legislatura, fase, id_ddl)""",
        [],
    )
    out = con.execute(_render(FASI_SQL, {"senato_ddl": clean})).fetchdf()
    assert list(out.columns) == ["legislatura", "fase", "id_ddl", "atto_id"]
    assert len(out) == 9  # 4 canoniche + 5 forme reali con suffisso minuscolo o '/'
    assert not out.duplicated(["legislatura", "fase", "id_ddl"]).any()
    assert all(f == f.upper() for f in out["fase"])
    assert set(out["fase"]) == {
        "S.100", "S.1545-BIS", "C.70", "S.926-BIS", "C.1603-BIS",
        "S.1689/I", "C.4127-BIS/I", "S.1184-BIS-B",
    }
    assert set(out["atto_id"]) == {
        "senato:100", "senato:101", "senato:102", "senato:106",
        "senato:107", "senato:108", "senato:109", "senato:110", "senato:111",
    }


def test_mart_relazioni_parlamentari_chiavi_e_regole(tmp_path):
    files = {
        "senato_firmatari": tmp_path / "senato_firmatari.parquet",
        "camera_firmatari": tmp_path / "camera_firmatari.parquet",
        "senato_relatori": tmp_path / "senato_relatori.parquet",
        "camera_relatori": tmp_path / "camera_relatori.parquet",
        "senato_votazioni_oggetto": tmp_path / "senato_votazioni_oggetto.parquet",
    }
    con = duckdb.connect()
    _copy(
        con,
        files["senato_firmatari"],
        """SELECT * FROM (VALUES
            (10, 100, true,  DATE '2020-01-01', NULL,
             'http://dati.senato.it/senatore/10'),
            (10, 100, false, DATE '2020-01-02', NULL,
             'http://dati.senato.it/senatore/10'),
            (NULL, 101, false, DATE '2020-01-01', NULL,
             'http://dati.camera.it/ocd/deputato.rdf/d123_19'),
            (12, 102, true, DATE '2020-01-01', DATE '2020-02-01',
             'http://dati.senato.it/senatore/12'),
            (NULL, 103, false, DATE '2020-01-01', NULL, 'non-un-uri')
        ) t(senatore_id, ddl_id, primo_firmatario, data_aggiunta_firma,
            data_ritiro_firma, deputato_url)""",
        [],
    )
    _copy(
        con,
        files["camera_firmatari"],
        """SELECT * FROM (VALUES
            (42, 7, 19, 'primo'),
            (42, 7, 19, 'altro')
        ) t(persona_id, atto_id, legislatura, ruolo)""",
        [],
    )
    _copy(
        con,
        files["senato_relatori"],
        """SELECT * FROM (VALUES
            (11, 104, 'Rel. Tizio'),
            (11, 104, 'Rel. Tizio')
        ) t(senatore_id, ddl_id, relatore_label)""",
        [],
    )
    _copy(
        con,
        files["camera_relatori"],
        """SELECT * FROM (VALUES
            (43, '19_8', DATE '2024-02-01', 19, 'Relatore'),
            (44, NULL, DATE '2024-02-01', 19, 'Relatore')
        ) t(deputato_id, atto_id_leg, data, legislatura, tipo)""",
        [],
    )
    _copy(
        con,
        files["senato_votazioni_oggetto"],
        """SELECT * FROM (VALUES
            ('123-1', 'approvato', 'finale', 19, 105,
             'http://dati.senato.it/votazione/123-1')
        ) t(votazione_id, esito, tipo_votazione, legislatura, ddl_id,
            votazione_uri)""",
        [],
    )

    out = con.execute(_render(REL_SQL, files)).fetchdf()
    assert list(out.columns) == [
        "relation",
        "source_id",
        "target_id",
        "weight",
        "evidence",
        "source_year",
        "target_year",
        "legislatura",
    ]
    assert not out.duplicated(["relation", "source_id", "target_id"]).any()
    assert len(out) == 6  # 2 firmatari Sen + 1 Camera + 1 rel Sen + 1 rel Cam + 1 vota

    by_key = out.set_index(["relation", "source_id", "target_id"])
    r = by_key.loc[("firmatario", "senatore:10", "senato:100")]
    assert r.weight == 2 and r.evidence == "primo_firmatario"
    r = by_key.loc[("firmatario", "deputato:123", "senato:101")]
    assert r.weight == 1 and r.evidence == "firmatario_deputato"
    r = by_key.loc[("firmatario", "deputato:42", "camera:19:7")]
    assert r.legislatura == 19 and r.evidence == "altro"
    r = by_key.loc[("relatore", "senatore:11", "senato:104")]
    assert r.evidence == "Rel. Tizio"
    r = by_key.loc[("relatore", "deputato:43", "camera:19:8")]
    assert r.source_year == 2024 and r.legislatura == 19
    r = by_key.loc[("vota", "votazione:123-1", "senato:105")]
    assert r.evidence == "approvato | finale" and r.legislatura == 19

    # firma ritirata e URI non parsabile non producono righe
    assert ("firmatario", "senatore:12", "senato:102") not in out.set_index(
        ["relation", "source_id", "target_id"]
    ).index


def test_mart_votazioni_senato_contratto(tmp_path):
    clean = tmp_path / "senato_votazioni_oggetto.parquet"
    con = duckdb.connect()
    _copy(
        con,
        clean,
        """SELECT * FROM (VALUES
            ('123-1', 'approvato', 'finale', 19, 'http://v/123-1')
        ) t(votazione_id, esito, tipo_votazione, legislatura, votazione_uri)""",
        [],
    )
    out = con.execute(_render(VOTI_SQL, {"senato_votazioni_oggetto": clean})).fetchdf()
    assert list(out.columns) == [
        "votazione_id",
        "votazione_uri",
        "esito",
        "tipo_votazione",
        "legislatura",
    ]
    assert len(out) == 1
    assert out.iloc[0]["votazione_id"] == "123-1"
