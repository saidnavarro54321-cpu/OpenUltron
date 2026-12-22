"""A small sample must not turn the whole corpus into Python objects."""

import importlib
import sys
import types

import pytest


class _Corpus:
    def __init__(self, n):
        self.n, self.listed = n, None

    def __len__(self):
        return self.n

    def select(self, idx):
        self.picked = _Corpus(len(idx))
        return self.picked

    def to_list(self):
        self.listed = self.n
        return [{"question": f"q{i}", "id": i} for i in range(self.n)]


@pytest.mark.parametrize(
    "name,cls",
    [
        ("toolorchestra", "ToolOrchestraDataset"),
        ("generalthoughts", "GeneralThoughtsDataset"),
    ],
)
def test_only_the_wanted_rows_are_listed(monkeypatch, name, cls):
    corpus = _Corpus(1000)
    fake = types.SimpleNamespace(load_dataset=lambda *a, **k: corpus)
    monkeypatch.setitem(sys.modules, "datasets", fake)
    mod = importlib.import_module(f"ultron.evals.datasets.{name}")
    getattr(mod, cls)().load(max_samples=5)
    assert corpus.listed is None and corpus.picked.listed == 5
