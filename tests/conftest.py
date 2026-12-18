import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


@pytest.fixture()
def fresh_db(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAIMGUARD_DB", str(tmp_path / "t.db"))
    monkeypatch.delenv("CLAIMGUARD_LIVE", raising=False)
    from claimguard import db
    db.init_db()
    return tmp_path
