import numpy as np

from src.index import Index, build, tokenize


def test_tokenizer_keeps_codes_whole_and_split():
    t = tokenize("Error E-4021 on NW-R200-EU")
    assert "e-4021" in t and "4021" in t and "nw-r200-eu" in t and "r200" in t


def test_build_and_reload_is_identical(tmp_path):
    build(index_dir=tmp_path)
    a, b = Index(tmp_path), Index(tmp_path)
    assert len(a) == a.dense.shape[0] > 200
    assert np.array_equal(a.dense, b.dense)
    assert [c.chunk_id for c in a.chunks] == [c.chunk_id for c in b.chunks]


def test_vectors_are_normalised(index):
    assert np.allclose(np.linalg.norm(index.dense, axis=1), 1.0, atol=1e-4)


def test_code_product_map(index):
    assert index.code_product["E-4021"] == "R200" and index.code_product["C-512"] == "CLOUD"
