import pytest

from chembl.input_set import random_sample, select_sources


def test_random_sample_is_deterministic_for_a_seed():
    available = list(range(1, 1001))
    first = random_sample(available, 10, seed=42)
    second = random_sample(available, 10, seed=42)
    assert first == second
    assert len(first) == 10
    assert first == sorted(first)
    assert set(first).issubset(set(available))


def test_random_sample_caps_at_pool_size():
    assert random_sample([1, 2, 3], 100, seed=1) == [1, 2, 3]


def test_select_sources_rejects_unknown_mode():
    with pytest.raises(ValueError):
        select_sources([1, 2, 3], "nonsense", 2, 1)
