import os
import tempfile

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    os.environ["CONVOFORGE_DB"] = path

    # app.db reads CONVOFORGE_DB at import time, so make sure every module
    # that caches it gets re-imported against this test's temp file.
    import importlib
    import app.db as db_module
    importlib.reload(db_module)
    import app.repository as repo_module
    importlib.reload(repo_module)
    import app.service as service_module
    importlib.reload(service_module)
    import app.main as main_module
    importlib.reload(main_module)

    db_module.init_db(reset=True)
    main_module.reset_app_state()

    with TestClient(main_module.app) as test_client:
        yield test_client

    os.remove(path)
