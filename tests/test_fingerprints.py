import io

import pyarrow.parquet as pq

from chembl.fingerprints import build_shards, compute_fingerprint


class FakeStore:
    def __init__(self):
        self.objects: dict[str, bytes] = {}

    def key(self, *parts):
        return "/".join(parts)

    def put_bytes(self, key, data):
        self.objects[key] = data


def _fake_fp(smiles):
    return None if smiles == "BAD" else smiles.encode()


def test_build_shards_batches_by_size():
    rows = [(i, f"CHEMBL{i}", "CCO") for i in range(5)]
    store = FakeStore()

    result = build_shards(rows, store, shard_size=2, fingerprint_fn=_fake_fp)

    assert result == {"molecules": 5, "skipped": 0, "shards": 3}
    assert len(store.objects) == 3
    assert "fingerprints/shard_00000.parquet" in store.objects


def test_build_shards_skips_unparseable_smiles():
    rows = [(1, "C1", "CCO"), (2, "C2", "BAD"), (3, "C3", "c1ccccc1")]
    store = FakeStore()

    result = build_shards(rows, store, shard_size=10, fingerprint_fn=_fake_fp)

    assert result == {"molecules": 2, "skipped": 1, "shards": 1}


def test_shard_is_readable_parquet_with_expected_schema():
    rows = [(1, "C1", "CCO"), (2, "C2", "c1ccccc1")]
    store = FakeStore()
    build_shards(rows, store, shard_size=10, fingerprint_fn=_fake_fp)

    key = next(iter(store.objects))
    table = pq.read_table(io.BytesIO(store.objects[key]))

    assert table.column_names == ["molregno", "chembl_id", "fp"]
    assert table.num_rows == 2


def test_compute_fingerprint_valid_and_invalid():
    assert compute_fingerprint("CCO", 2, 2048) is not None
    assert compute_fingerprint("not_a_smiles", 2, 2048) is None


def test_fingerprint_reloads_into_rdkit_bitvect():
    from rdkit.DataStructs import ExplicitBitVect

    blob = compute_fingerprint("c1ccccc1", 2, 2048)
    bitvect = ExplicitBitVect(blob)

    assert bitvect.GetNumBits() == 2048
