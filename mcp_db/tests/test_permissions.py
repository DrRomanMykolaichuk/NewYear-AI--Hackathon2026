import unittest
from mcp_db.permissions import allowed

class PermissionTests(unittest.TestCase):
    def test_matrix(self):
        for action in ("create_run","manual","dialogue","decision","recommendation"):
            for role in ("head","education","research","unknown","",None,[]):
                expected = role in ("education","research") if action=="recommendation" else role=="head"
                with self.subTest(action=action,role=role):
                    self.assertEqual(allowed(action,role),expected)
        self.assertFalse(allowed("unknown","head"))
        self.assertFalse(allowed(None,"head"))
