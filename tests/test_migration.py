import pandas as pd
import pytest

import migrate_legacy_csvs

LEGACY_CAMARA = (
    "id,siglaTipo,numero,ano,nomeDoProjeto,ementa,autor,"
    "dataApresentacao,urlInteiroTeor\n"
    "1,PL,1,2026,PL 1/2026,texto da ementa,fulana,2026-01-01,http://x\n"
)
LEGACY_SENADO = (
    "id,SiglaSubtipoMateria,NumeroMateria,AnoMateria,NomedoProjeto,Ementa,Autor,"
    "DataDaTramitação\n"
    "2,PLS,10,2025,PLS 10/2025,ementa do senado,ciclano,2025-05-05\n"
)


@pytest.fixture(autouse=True)
def folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_migrates_camara_to_canonical(folder):
    (folder / "camara.csv").write_text(LEGACY_CAMARA, encoding="utf-8")

    migrate_legacy_csvs.migrate_file("camara.csv")

    df = pd.read_csv("camara.csv")
    assert list(df.columns) == [
        "id", "sigla_tipo", "numero", "ano", "nome_projeto", "ementa", "autor",
        "data_apresentacao", "url_inteiro_teor",
    ]
    assert df.loc[0, "ementa"] == "texto da ementa"
    assert df.loc[0, "url_inteiro_teor"] == "http://x"
    assert (folder / "camara.csv.bak").exists()


def test_migrates_senado_to_canonical(folder):
    (folder / "senado.csv").write_text(LEGACY_SENADO, encoding="utf-8")

    migrate_legacy_csvs.migrate_file("senado.csv")

    df = pd.read_csv("senado.csv")
    assert list(df.columns) == [
        "id", "sigla_tipo", "numero", "ano", "nome_projeto", "ementa", "autor",
        "data_tramitacao",
    ]
    assert df.loc[0, "data_tramitacao"] == "2025-05-05"


def test_is_idempotent(folder):
    (folder / "camara.csv").write_text(LEGACY_CAMARA, encoding="utf-8")

    migrate_legacy_csvs.migrate_file("camara.csv")
    after_first = (folder / "camara.csv").read_bytes()
    migrate_legacy_csvs.migrate_file("camara.csv")

    assert (folder / "camara.csv").read_bytes() == after_first


def test_empty_file_is_skipped(folder):
    (folder / "camara.csv").write_bytes(b"")

    migrate_legacy_csvs.migrate_file("camara.csv")

    assert (folder / "camara.csv").read_bytes() == b""
    assert not (folder / "camara.csv.bak").exists()


def test_missing_file_is_skipped(folder):
    migrate_legacy_csvs.migrate_file("camara.csv")


def test_unknown_house_file_is_refused(folder):
    (folder / "assembleia.csv").write_text("id,Ementa\n1,x\n", encoding="utf-8")

    with pytest.raises(ValueError, match="which house"):
        migrate_legacy_csvs.migrate_file("assembleia.csv")
