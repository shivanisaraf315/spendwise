"""Run from backend with python ../tests/identity_qa.py and the demo Auth emulator."""
import os
import subprocess
import sys
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path.cwd()))
os.environ["FIREBASE_AUTH_EMULATOR_HOST"] = "127.0.0.1:9099"

import firebase_admin
import uvicorn
from app.config import Settings
from app.infrastructure.database import database_engine, metadata
from app.main import create_app
from sqlalchemy.schema import CreateSchema, DropSchema


@asynccontextmanager
async def lifespan(application):
    settings = Settings()
    assert settings.app_env == "development"
    schema = "test_" + uuid4().hex
    engine = database_engine(settings).execution_options(schema_translate_map={None: schema})
    application.state.engine = engine
    application.state.firebase = firebase_admin.initialize_app(options={"projectId": "demo-spendwise"})
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
        metadata.create_all(conn, checkfirst=False)
    try:
        yield
    finally:
        with engine.begin() as conn:
            metadata.drop_all(conn, checkfirst=False)
            conn.execute(DropSchema(schema))
        engine.dispose()
        firebase_admin.delete_app(application.state.firebase)


def main():
    application = create_app(Settings(_env_file=None, app_env="test",
                                      cors_origins=["http://localhost:5173"]))
    application.router.lifespan_context = lifespan
    server = uvicorn.Server(uvicorn.Config(application, host="127.0.0.1", port=8001,
                                           log_level="critical", access_log=False))
    thread = threading.Thread(target=server.run)
    thread.start()
    try:
        for _ in range(150):
            if server.started:
                break
            time.sleep(.1)
        assert server.started
        subprocess.run(["node", "../tests/identity.cjs"], check=True, timeout=300)
    finally:
        server.should_exit = True
        thread.join()


if __name__ == "__main__":
    main()
