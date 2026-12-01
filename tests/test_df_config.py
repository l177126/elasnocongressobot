import re

import pytest

import df_config
from conftest import SRC

MODEL_COLUMNS = [
    "tema_1", "tema_2", "classification", "probabilities",
    "posicao_llm", "classification_posicao_final",
]


def maps():
    return {"camara": df_config.RENAME_MAP_CAMARA, "senado": df_config.RENAME_MAP_SENADO}


def test_canonical_list_has_60_distinct_columns():
    assert len(df_config.CANONICAL_COLUMNS) == 60
    assert len(set(df_config.CANONICAL_COLUMNS)) == 60
    assert df_config.CANONICAL_COLUMNS[:3] == ["id", "sigla_tipo", "numero"]
    assert df_config.CANONICAL_COLUMNS[-6:] == MODEL_COLUMNS


@pytest.mark.parametrize("casa, size", [("camara", 41), ("senado", 27)])
def test_rename_map_targets_are_unique_canonical_columns(casa, size):
    targets = list(maps()[casa].values())
    assert len(targets) == len(set(targets)) == size
    assert set(targets) <= set(df_config.CANONICAL_COLUMNS)


@pytest.mark.parametrize("casa", ["camara", "senado"])
def test_every_key_set_by_the_spider_is_mapped(casa):
    source = (SRC / "elasnocongresso" / "spiders" / f"{casa}_spider.py").read_text(encoding="utf-8")
    assignments = re.findall(r'((?:item\["[^"]+"\](?:,\s*)?)+\)?\s*=(?!=))', source)
    keys = {key for chunk in assignments for key in re.findall(r'item\["([^"]+)"\]', chunk)}
    assert keys == set(maps()[casa])


def test_maps_and_model_columns_cover_the_whole_list():
    covered = set(MODEL_COLUMNS)
    for rename_map in maps().values():
        covered |= set(rename_map.values())
    assert covered == set(df_config.CANONICAL_COLUMNS)


def test_no_old_name_is_also_a_canonical_name():
    old = {k for rename_map in maps().values() for k, v in rename_map.items() if k != v}
    assert not old & set(df_config.CANONICAL_COLUMNS)


def test_old_column_lists_are_gone():
    assert not hasattr(df_config, "COLUMNS")


def test_to_canonical_renames_camara_keys():
    item = {"id": "1", "siglaTipo": "PL", "nomeDoProjeto": "PL 1/2026"}

    assert df_config.to_canonical(item, "camara") == {
        "id": "1", "sigla_tipo": "PL", "nome_projeto": "PL 1/2026",
    }


def test_to_canonical_renames_senado_keys():
    item = {"id": "2", "Ementa": "texto", "DataDaTramitação": "2025-05-05"}

    assert df_config.to_canonical(item, "senado") == {
        "id": "2", "ementa": "texto", "data_tramitacao": "2025-05-05",
    }


def test_to_canonical_keeps_unmapped_keys():
    item = {"id": "1", "extra": "x"}

    assert df_config.to_canonical(item, "camara") == {"id": "1", "extra": "x"}


def test_to_canonical_does_not_mutate_the_input():
    item = {"id": "1", "Ementa": "texto"}

    df_config.to_canonical(item, "senado")

    assert item == {"id": "1", "Ementa": "texto"}


def test_to_canonical_unknown_house_raises():
    with pytest.raises(KeyError):
        df_config.to_canonical({}, "assembleia")
