import importlib
from types import SimpleNamespace

import pandas as pd
import pytest
import torch

from df_config import CANONICAL_COLUMNS

EMENTA = "Altera a Lei Maria da Penha"


class FakeTokenizer:
    def __init__(self):
        self.texts = []

    def __call__(self, text, **kwargs):
        self.texts.append(text)
        return {"input_ids": torch.tensor([[1]])}


class FakeModel:
    def __init__(self, logits):
        self.logits = torch.tensor([logits])

    def __call__(self, **tokens):
        return SimpleNamespace(logits=self.logits)


@pytest.fixture
def run_models(tmp_path, monkeypatch):
    """run_models writes logs to ../logs on import, so import it from a temporary folder."""
    workdir = tmp_path / "src"
    workdir.mkdir()
    monkeypatch.chdir(workdir)
    module = importlib.import_module("run_models")
    monkeypatch.setattr(module, "API_TOKEN", None)
    monkeypatch.setattr(module, "DEVICE", "cpu")
    return module


@pytest.fixture
def tema():
    return FakeModel([0.1, 2.0, 1.0]), FakeTokenizer(), {0: "economia", 1: "genero", 2: "direitos sociais"}


@pytest.fixture
def posicao():
    return FakeModel([0.0, 1.0]), FakeTokenizer(), {0: 0, 1: 1}


def frame(**values):
    row = dict.fromkeys(CANONICAL_COLUMNS)
    row.update({"id": 1, "ementa": EMENTA, **values})
    return pd.DataFrame([row])


@pytest.mark.parametrize("dataset, expected", [("senado", EMENTA.lower()), ("camara", EMENTA)])
def test_position_model_lowercases_only_the_senado(run_models, tema, posicao, dataset, expected):
    run_models.classify(frame(), dataset, tema, posicao)

    assert posicao[1].texts == [expected]


@pytest.mark.parametrize("dataset", ["senado", "camara"])
def test_theme_model_lowercases_both_houses(run_models, tema, posicao, dataset):
    run_models.classify(frame(), dataset, tema, posicao)

    assert tema[1].texts == [EMENTA.lower()]


@pytest.mark.parametrize("dataset", ["senado", "camara"])
def test_output_has_canonical_columns_and_model_results(run_models, tema, posicao, dataset):
    result = run_models.classify(frame(), dataset, tema, posicao)

    assert list(result.columns) == CANONICAL_COLUMNS
    row = result.iloc[0]
    # The keyword rule matches first, then the model's best class fills the second theme
    assert (row["tema_1"], row["tema_2"]) == ("Lei Maria da Penha", "genero")
    assert row["classification"] == 1
    assert row["probabilities"] == 0.73
    assert pd.isna(row["posicao_llm"])
    assert pd.isna(row["classification_posicao_final"])


def test_full_text_score_keeps_the_texto_column(run_models, tema, posicao, monkeypatch):
    downloaded, prompts = [], []
    monkeypatch.setattr(run_models, "API_TOKEN", "token")
    monkeypatch.setattr(run_models, "textfrompdf", lambda url: downloaded.append(url) or "texto do PDF")
    monkeypatch.setattr(run_models, "inference", lambda text, token, model: prompts.append(text) or "1")

    result = run_models.classify(
        frame(texto="texto da API", url_inteiro_teor="https://example.test/pl.pdf"),
        "camara", tema, posicao,
    )

    assert list(result.columns) == CANONICAL_COLUMNS
    assert downloaded == ["https://example.test/pl.pdf"]
    assert prompts == ["texto do PDF"]
    row = result.iloc[0]
    assert row["texto"] == "texto da API"
    assert row["posicao_llm"] == 1
    assert row["classification_posicao_final"] == pytest.approx((0.73 + 1) / 2)


def test_senado_never_downloads_the_full_text(run_models, tema, posicao, monkeypatch):
    def fail(*args):
        raise AssertionError("the Senado must not use the full text step")

    monkeypatch.setattr(run_models, "API_TOKEN", "token")
    monkeypatch.setattr(run_models, "textfrompdf", fail)
    monkeypatch.setattr(run_models, "inference", fail)

    result = run_models.classify(frame(), "senado", tema, posicao)

    assert pd.isna(result.iloc[0]["posicao_llm"])


def test_old_format_data_is_refused(run_models, tema, posicao):
    old = pd.DataFrame([{"id": 1, "Ementa": EMENTA}])

    with pytest.raises(ValueError, match="Ementa"):
        run_models.classify(old, "senado", tema, posicao)


@pytest.mark.parametrize("token", [None, "token"])
def test_file_with_header_only_keeps_the_header(run_models, tema, posicao, monkeypatch, token):
    monkeypatch.setattr(run_models, "API_TOKEN", token)

    result = run_models.classify(pd.DataFrame(columns=CANONICAL_COLUMNS), "camara", tema, posicao)

    assert list(result.columns) == CANONICAL_COLUMNS
    assert len(result) == 0
