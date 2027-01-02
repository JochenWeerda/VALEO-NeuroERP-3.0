"""Regression for statement-scoped bank statistics without a database."""
from unittest import IsolatedAsyncioTestCase
from unittest.mock import MagicMock

from fastapi import HTTPException
from app.api.v1.endpoints.auto_matching import get_matching_statistics


class BankStatisticsScope(IsolatedAsyncioTestCase):
    async def test_scope_before_grouping(self):
        for tenant, statement in (("t1", "s1"), ("t2", "s2"), ("t1", None)):
            with self.subTest(tenant=tenant, statement=statement):
                db = MagicMock()
                db.execute.return_value.fetchone.return_value = (2, 0, 2)
                db.execute.return_value.scalar.return_value = 0
                db.execute.return_value.fetchall.return_value = []
                result = await get_matching_statistics(statement, tenant, db)
                self.assertEqual((result.total_lines, result.unmatched_lines), (2, 2))
                self.assertEqual(db.execute.call_count, 4)
                for call in db.execute.call_args_list[2:]:
                    query, params = call.args
                    where = str(query).split("GROUP BY")[0]
                    self.assertEqual(where.count("tenant_id = :tenant_id"), 2)
                    self.assertIn("statement_id = :statement_id", where)
                    self.assertIn(":all_statements OR", where)
                    self.assertEqual(params, dict(tenant_id=tenant, statement_id=statement,
                                                  all_statements=statement is None))

    async def test_failed_query_is_not_an_empty_statement(self):
        db = MagicMock()
        db.execute.side_effect = RuntimeError("private-value")
        with self.assertLogs(level="ERROR") as logs, self.assertRaises(HTTPException) as error:
            await get_matching_statistics("s1", "t1", db)
        self.assertEqual(error.exception.status_code, 503)
        self.assertNotIn("private-value", str(logs.output) + str(error.exception.detail))
