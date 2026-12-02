import duckdb
import pytest

from tells.ingest.store import ingest
from tests.fixtures.synth import write_dataset


@pytest.fixture(scope="session")
def fixture_db_path(tmp_path_factory):
    tmp = tmp_path_factory.mktemp("fixture_db")
    db = tmp / "t.duckdb"
    ingest(write_dataset(tmp / "data"), db, workers=1)
    return db


@pytest.fixture(scope="session")
def fixture_db(fixture_db_path):
    con = duckdb.connect(str(fixture_db_path), read_only=True)
    yield con
    con.close()
