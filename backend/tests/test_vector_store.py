"""Unit tests for the FAISS vector store (no database, no API)."""

import faiss
import numpy as np
import pytest

from app.rag.vector_store import FaissVectorStore, VectorStoreError


def unit_vectors(*rows):
    array = np.asarray(rows, dtype="float32")
    faiss.normalize_L2(array)
    return array


@pytest.fixture()
def store(tmp_path):
    return FaissVectorStore(tmp_path / "test.index")


def test_empty_store_returns_no_results(store):
    assert store.size == 0
    assert store.search(unit_vectors([1, 0, 0]), k=3) == []


def test_search_returns_closest_first_with_our_ids(store):
    store.add([100, 200, 300], unit_vectors([1, 0, 0], [0, 1, 0], [0.9, 0.1, 0]))

    hits = store.search(unit_vectors([1, 0, 0]), k=2)

    assert [hit.chunk_id for hit in hits] == [100, 300]
    assert hits[0].score == pytest.approx(1.0)  # identical direction
    assert hits[0].score > hits[1].score


def test_k_larger_than_index_returns_only_existing(store):
    store.add([1], unit_vectors([1, 0]))

    assert len(store.search(unit_vectors([1, 0]), k=10)) == 1


def test_remove_by_id(store):
    store.add([1, 2], unit_vectors([1, 0], [0, 1]))

    store.remove([1])

    assert store.size == 1
    assert [hit.chunk_id for hit in store.search(unit_vectors([1, 0]), k=5)] == [2]


def test_index_is_persisted_and_reloaded(tmp_path):
    path = tmp_path / "persist.index"
    FaissVectorStore(path).add([7, 8], unit_vectors([1, 0], [0, 1]))

    reloaded = FaissVectorStore(path)  # simulates a backend restart

    assert reloaded.size == 2
    assert reloaded.search(unit_vectors([0, 1]), k=1)[0].chunk_id == 8


def test_changed_embedding_size_is_detected(store):
    store.add([1], unit_vectors([1, 0, 0]))

    with pytest.raises(VectorStoreError, match="rebuild_index"):
        store.add([2], unit_vectors([1, 0, 0, 0]))


def test_reset_deletes_everything(store):
    store.add([1], unit_vectors([1, 0]))

    store.reset()

    assert store.size == 0
    assert not store.index_path.exists()
