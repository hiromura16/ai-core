import asyncio
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from mcp import Client, StdioServerParameters

from lab.__main__ import evaluate
from lab.audit import _path, audit, performance, recent_events
from lab.warehouse import inspection_summary, search_inspections, warehouse


class LabTests(unittest.TestCase):
    def setUp(self):
        state = self.enterContext(TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, {
            "XDG_STATE_HOME": state,
            "AI_CORE_PHOENIX": "0",
        }))

    def test_retrieval_scope_and_sql_isolation(self):
        self.assertTrue(all(item["lexical_match"] for item in evaluate(None)))
        self.assertEqual(inspection_summary("east")["equipment_count"], 2)
        self.assertEqual(search_inspections("east' OR 1=1 --", "pump"), [])
        with warehouse() as db:
            self.assertFalse(db.execute("SELECT current_setting('enable_external_access')").fetchone()[0])
            self.assertTrue(db.execute("SELECT current_setting('lock_configuration')").fetchone()[0])

    def test_audit_keeps_legacy_history_without_creating_a_second_database(self):
        state = Path(os.environ["XDG_STATE_HOME"])
        legacy = state / "foundation-ai-lab"
        legacy.mkdir(mode=0o700)
        with audit("duckdb.summary"):
            pass
        self.assertEqual(_path(), legacy / "audit.sqlite3")
        self.assertEqual(len(recent_events()), 1)
        self.assertFalse((state / "ai_core_lab").exists())
        (state / "ai_core_lab").mkdir(mode=0o700)
        with self.assertRaisesRegex(RuntimeError, "Two lab audit directories"):
            _path()

    def test_new_audit_uses_canonical_name(self):
        state = Path(os.environ["XDG_STATE_HOME"])
        self.assertEqual(_path(), state / "ai_core_lab" / "audit.sqlite3")

    def test_mcp_stdio_and_audit(self):
        async def run():
            params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "lab.mcp_server"],
                cwd=Path(__file__).resolve().parents[1],
                env={"XDG_STATE_HOME": os.environ["XDG_STATE_HOME"]},
            )
            async with Client(params) as client:
                tools = {tool.name for tool in (await client.list_tools()).tools}
                self.assertEqual(tools, {"find_inspections", "summarize_inspections"})
                allowed = await client.call_tool("find_inspections", {"site": "west", "query": "pump", "limit": 1})
                self.assertFalse(allowed.is_error)
                self.assertIn("west-pump", str(allowed.content))
                denied = await client.call_tool("summarize_inspections", {"site": "private-site"})
                self.assertTrue(denied.is_error)

        asyncio.run(run())
        events = recent_events()
        self.assertEqual([event["decision"] for event in events], ["deny", "allow"])
        self.assertNotIn("private-site", str(events))
        self.assertNotIn("west-pump", str(events))
        self.assertEqual(sum(item["blocked"] for item in performance()), 1)
