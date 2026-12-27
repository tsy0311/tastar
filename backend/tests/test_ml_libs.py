"""Calls into transformers and datasets, using local data and a tiny model: no downloads."""
import inspect

import datasets
import pandas as pd
import pytest
import transformers

from ml.scripts import download_datasets, train_transformer_models
from ml.utils import data_loader


@pytest.fixture()
def hub(monkeypatch):
    """Replace load_dataset with a local stand-in and record what was asked for."""
    calls = []

    def fake(path, *args, **kwargs):
        calls.append((path, kwargs))
        return datasets.Dataset.from_dict({
            "text": ["a short local text for the test"],
            "label": [0],
            "tokens": [["Acme", "pays"]],
            "ner_tags": [[3, 0]],
        })

    monkeypatch.setattr(datasets, "load_dataset", fake)
    monkeypatch.setitem(__import__("sys").modules, "kaggle", None)
    for name in [n for n in dir(download_datasets) if n == "download_kaggle_dataset"]:
        monkeypatch.setattr(download_datasets, name, lambda *a, **k: None)
    return calls


def _check(calls, expected):
    names = [name for name, _ in calls]
    assert set(expected) <= set(names)
    # huggingface-hub needs "namespace/name"; datasets no longer runs remote code
    assert all("/" in name for name in names)
    assert not any("trust_remote_code" in kwargs for _, kwargs in calls)


def test_sample_data_dataset_names(hub, monkeypatch):
    monkeypatch.setattr(data_loader.requests, "get", lambda *a, **k: type("R", (), {"status_code": 404})())
    data_loader._download_sample_data()
    _check(hub, ["fancyzhx/ag_news", "Yelp/yelp_review_full", "fancyzhx/amazon_polarity"])


def test_download_script_dataset_names(hub, tmp_path):
    download_datasets.download_document_datasets(str(tmp_path), limit=1)
    download_datasets.download_sentiment_datasets(str(tmp_path), limit=1)
    download_datasets.download_entity_extraction_datasets(str(tmp_path), limit=1)
    _check(hub, ["fancyzhx/ag_news", "stanfordnlp/imdb", "Yelp/yelp_review_full", "eriktks/conll2003"])
    assert dict(hub)["eriktks/conll2003"]["revision"] == "refs/convert/parquet"


@pytest.mark.parametrize("train", [
    train_transformer_models.train_transformer_document_classifier,
    train_transformer_models.train_transformer_sentiment_analyzer,
])
def test_transformer_training_calls(train, tmp_path, monkeypatch):
    vocab = tmp_path / "vocab.txt"
    vocab.write_text("\n".join(["[PAD]", "[UNK]", "[CLS]", "[SEP]", "[MASK]", "good", "bad"]))
    model_dir = tmp_path / "tiny"
    transformers.BertTokenizer(str(vocab)).save_pretrained(model_dir)
    config = transformers.DistilBertConfig(vocab_size=7, dim=8, hidden_dim=16, n_layers=1, n_heads=2)
    transformers.DistilBertForSequenceClassification(config).save_pretrained(model_dir)
    pd.DataFrame({"text": ["good", "bad"] * 5, "label": ["a", "b"] * 5}).to_csv(tmp_path / "data.csv", index=False)

    accepted = inspect.signature(transformers.TrainingArguments).parameters
    seen = {}

    def fake_args(**kwargs):
        assert set(kwargs) <= set(accepted)
        return kwargs

    class FakeTrainer:
        # The real Trainer needs accelerate, which requirements.txt does not list
        def __init__(self, **kwargs):
            seen.update(kwargs)

        def train(self):
            pass

        def evaluate(self):
            return {"eval_accuracy": 1.0, "eval_f1": 1.0}

    monkeypatch.setattr(train_transformer_models, "TrainingArguments", fake_args)
    monkeypatch.setattr(train_transformer_models, "Trainer", FakeTrainer)
    train(str(tmp_path / "data.csv"), str(model_dir), str(tmp_path / "out"), epochs=1, batch_size=2)

    batch = seen["train_dataset"][0]
    assert len(batch["input_ids"]) == 512
    assert (tmp_path / "out" / "model" / "config.json").exists()
