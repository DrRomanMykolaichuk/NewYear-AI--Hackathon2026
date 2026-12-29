"""Lifecycle of the private PostgreSQL 17 cluster (S2)."""
import os
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock
from portable_pg import Manager

DATABASE = "virtual_department"
REPO = Path(__file__).resolve().parents[1]


def cluster_home():
    configured = os.environ.get("DEPARTMENT_PG_HOME")
    if configured:
        home = Path(configured).expanduser().resolve()
    elif Path("/workspaces").is_dir() and REPO.is_relative_to(Path("/workspaces")):
        home = Path("/workspaces") / ".virtual-department-pg" / REPO.name
    else:
        home = Path.home() / ".virtual-department-pg" / REPO.name
    home = home.resolve()
    if home == REPO or home.is_relative_to(REPO) or REPO.is_relative_to(home):
        raise ValueError("PostgreSQL home must be outside the repository")
    return home


@contextmanager
def running_cluster(home=None):
    """Yield a ready Manager; stop only the cluster started by this owner."""
    home = Path(home).expanduser().resolve() if home is not None else cluster_home()
    if home == REPO or home.is_relative_to(REPO) or REPO.is_relative_to(home):
        raise ValueError("PostgreSQL home must be outside the repository")
    home.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    lock = FileLock(str(home) + ".owner.lock", timeout=0)
    with lock:
        pg = Manager(home, port=0)
        if pg.status()["state"] == "running":
            raise RuntimeError("Cluster already running; stop its owner first")
        try:
            pg.start()
            pg.create(DATABASE)
            status = pg.status()
            if status["state"] != "running" or status["version"].split(".")[0] != "17":
                raise RuntimeError("PostgreSQL 17 is required")
            with pg.connect(DATABASE) as conn:
                conn.execute("SELECT 1").fetchone()
            yield pg
        finally:
            pg.stop()
