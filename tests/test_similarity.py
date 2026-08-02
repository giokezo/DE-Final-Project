import io

import pyarrow.parquet as pq

from chembl.fingerprints import build_shards, compute_fingerprint
from chembl.similarity import run_similarity, top_k_with_tie_flag


class FakeStore:
    def __init__(self):
        self.objects: dict[str, bytes] = {}
        self.prefix = "final_task/kezevadze_giorgi"

    def key(self, *parts):
        return "/".join([self.prefix, *parts])

    def put_bytes(self, key, data):
        self.objects[key] = data

    def get_bytes(self, key):
        return self.objects[key]

    def list_keys(self, prefix):
        return [key for key in self.objects if key.startswith(prefix)]


def _scored(*scores):
    return [(i, f"CHEMBL{i}", score) for i, score in enumerate(scores)]


def test_top_k_orders_and_flags_no_ties():
    result = top_k_with_tie_flag(_scored(0.9, 0.5, 0.8, 0.7), k=3)
    assert [r["similarity"] for r in result] == [0.9, 0.8, 0.7]
    assert not any(r["has_duplicates_of_last_largest_score"] for r in result)


def test_top_k_flags_boundary_when_ties_are_cut():
    result = top_k_with_tie_flag(_scored(0.9, 0.8, 0.7, 0.7, 0.7), k=3)
    flags = [r["has_duplicates_of_last_largest_score"] for r in result]
    assert flags == [False, False, True]


def test_top_k_no_flag_when_all_ties_included():
    result = top_k_with_tie_flag(_scored(0.9, 0.7, 0.7), k=3)
    assert not any(r["has_duplicates_of_last_largest_score"] for r in result)


def test_top_k_handles_fewer_than_k():
    result = top_k_with_tie_flag(_scored(0.5, 0.4), k=10)
    assert len(result) == 2
    assert not any(r["has_duplicates_of_last_largest_score"] for r in result)


def test_run_similarity_end_to_end_excludes_self_and_writes_results():
    store = FakeStore()
    rows = [(1, "CHEMBL1", "CCO"), (2, "CHEMBL2", "CCN"), (3, "CHEMBL3", "c1ccccc1")]
    build_shards(
        rows, store, shard_size=10, fingerprint_fn=lambda s: compute_fingerprint(s, 2, 2048)
    )

    result = run_similarity(dsn="unused", store=store)

    assert result == {"sources": 3, "targets": 3, "top10_rows": 6}
    assert store.key("similarity", "CHEMBL1.parquet") in store.objects

    top10_bytes = store.objects[store.key("top10", "top10.parquet")]
    top10 = pq.read_table(io.BytesIO(top10_bytes)).to_pydict()
    for source, target in zip(top10["source_molregno"], top10["target_molregno"], strict=True):
        assert source != target
