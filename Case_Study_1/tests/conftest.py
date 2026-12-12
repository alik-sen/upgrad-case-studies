import copy
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.index import INDEX_DIR, Index, build, load_config  # noqa: E402
from src.pipeline import Assistant  # noqa: E402


@pytest.fixture(scope="session")
def cfg():
    return load_config()


@pytest.fixture(scope="session")
def index():
    if not (INDEX_DIR / "dense.npy").exists():
        build()
    return Index()


from fakes import FakeLLM  # noqa: E402,F401


@pytest.fixture
def make_assistant(index, cfg, tmp_path):
    def _make(llm=None):
        return Assistant(copy.deepcopy(cfg), index, llm=llm, log=False, esc_dir=tmp_path / "esc")
    return _make


@pytest.fixture
def asst(make_assistant):
    return make_assistant()


@pytest.fixture
def golden():
    import json
    return [json.loads(l) for l in open(ROOT / "eval" / "golden_set.jsonl")]
