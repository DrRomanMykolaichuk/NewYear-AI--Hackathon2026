"""Lifecycle of the private PostgreSQL 17 cluster (S2)."""
import errno
import os
import socket
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock
from portable_pg import Manager
from portable_pg.runtime import ManagerError, Runtime

DATABASE = "virtual_department"
REPO = Path(__file__).resolve().parents[1]


class _RestartRuntime(Runtime):
    """Compatibility with the plain bind check of portable_pg b21ae5b on Linux."""

    def start(self, port):
        try:
            return super().start(port)
        except ManagerError as exc:
            # free_port() failed after running() and verify(). A closed PostgreSQL
            # connection can still own this local address for the TCP TIME_WAIT.
            if (not sys.platform.startswith("linux") or not isinstance(exc.__cause__, OSError)
                    or exc.__cause__.errno != errno.EADDRINUSE):
                raise
            try:
                with socket.socket() as probe:
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                    probe.bind(("127.0.0.1", port))
                    probe.listen(1)  # Never share a port with a live listener.
            except OSError:
                raise exc from None
        # Same native start as the pinned runtime. Both owner locks remain held.
        # Manager.start() still checks the actual data directory before use.
        self.run("pg_ctl", "-D", self.data, "-l", self.home / "postgres.log",
                 "-w", "-t", "60", "start", cwd=self.home, stdout=subprocess.DEVNULL)
        return True


class _ClusterManager(Manager):
    def _runtime(self):
        return _RestartRuntime(self.home, self.bin_dir)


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
        pg = _ClusterManager(home, port=0)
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
