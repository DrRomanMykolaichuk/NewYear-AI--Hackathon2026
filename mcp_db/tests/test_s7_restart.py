"""Linux loopback restart of the same cluster, including an occupied port."""
import socket
import sys
import tempfile
import unittest
from pathlib import Path

from portable_pg.runtime import ManagerError

from mcp_db.cluster import DATABASE, running_cluster


@unittest.skipUnless(sys.platform.startswith("linux"), "Linux TCP reuse semantics")
class RestartTests(unittest.TestCase):
    def test_listener_is_protected_and_time_wait_allows_restart(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder) / "pg"
            with running_cluster(home) as pg:
                port = pg.status()["port"]
                with pg.connect(DATABASE) as conn:
                    conn.execute("CREATE TABLE marker AS SELECT 37 AS value")
            address = ("127.0.0.1", port)
            with socket.socket() as listener:
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                listener.bind(address)
                listener.listen()
                listener.settimeout(3)
                with self.assertRaises(ManagerError):
                    with running_cluster(home):
                        self.fail("Another listener owns this port")
                # Close the server end first, forcing TIME_WAIT on this port.
                with socket.create_connection(address, timeout=3) as client:
                    listener.accept()[0].close()
                    self.assertEqual(client.recv(1), b"")
            with socket.socket() as plain, self.assertRaises(OSError):
                plain.bind(address)
            with running_cluster(home) as pg:
                self.assertEqual(pg.status()["port"], port)
                with pg.connect(DATABASE) as conn:
                    self.assertEqual(conn.execute("SELECT value FROM marker").fetchone(), (37,))
