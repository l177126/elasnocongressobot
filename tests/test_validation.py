import logging

import pandas as pd
import pytest

from df_config import CANONICAL_COLUMNS
from utils_df_validation import validate_columns


def full_frame():
    return pd.DataFrame([{column: f"value_{column}" for column in CANONICAL_COLUMNS}])


def test_keeps_every_canonical_column_and_value():
    result = validate_columns(full_frame(), "camara")

    assert list(result.columns) == CANONICAL_COLUMNS
    for column in ["uri", "texto", "sigla_tipo", "numero", "ano"]:
        assert result.loc[0, column] == f"value_{column}"


def test_reorders_columns():
    shuffled = full_frame()[list(reversed(CANONICAL_COLUMNS))]

    assert list(validate_columns(shuffled, "senado").columns) == CANONICAL_COLUMNS


def test_complete_frame_logs_no_warning(caplog):
    with caplog.at_level(logging.WARNING):
        validate_columns(full_frame(), "camara")

    assert caplog.records == []


def test_missing_column_is_added_empty_with_a_warning(caplog):
    with caplog.at_level(logging.WARNING):
        result = validate_columns(full_frame().drop(columns=["ementa"]), "senado")

    assert list(result.columns) == CANONICAL_COLUMNS
    assert pd.isna(result.loc[0, "ementa"])
    assert "ementa" in caplog.text
    assert "senado" in caplog.text


def test_unknown_column_is_dropped_with_a_warning(caplog):
    frame = full_frame().assign(surpresa="x")

    with caplog.at_level(logging.WARNING):
        result = validate_columns(frame, "camara")

    assert "surpresa" not in result.columns
    assert "surpresa" in caplog.text


@pytest.mark.parametrize("old_name", ["urlInteiroTeor", "Ementa"])
def test_old_column_name_is_refused(old_name):
    frame = full_frame().assign(**{old_name: "x"})

    with pytest.raises(ValueError, match=old_name):
        validate_columns(frame, "camara")


def test_input_frame_is_not_modified():
    frame = full_frame().drop(columns=["ementa"]).assign(surpresa="x")
    before = frame.copy()

    validate_columns(frame, "camara")

    pd.testing.assert_frame_equal(frame, before)
