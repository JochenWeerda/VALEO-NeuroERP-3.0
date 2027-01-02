"""Customer revocation contract without database or HTTP dependencies."""
import unittest
from unittest.mock import MagicMock
from app.services.customer_mandate_audit import WithdrawalStore, withdraw_mandate
from dataclasses import replace
from datetime import datetime, timezone

from app.services.customer_mandate_policy import (
    CustomerMandate, evaluate_customer_mandate, revoke_customer_mandate,
)


class CustomerRevocationTest(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2027, 1, 2, tzinfo=timezone.utc)
        self.grant = CustomerMandate(
            mandate_id="m", mandate_version=2, tenant_id="t", customer_id="c",
            advisor_actor_id="rep", granted_by_actor_id="owner",
            permissions=frozenset({"rations.read"}), valid_from=self.now, purpose="feeding_advice",
        )
        self.args = dict(tenant_id="t", customer_id="c", customer_actor_id="owner",
                         expected_id="m", expected_version=2, now=self.now)

    def test_revocation_invalidates_access_and_preserves_history(self):
        result = revoke_customer_mandate(self.grant, **self.args)
        self.assertEqual(result, replace(self.grant, mandate_version=3, revoked_at=self.now))
        self.assertIsNone(self.grant.revoked_at)
        decision = evaluate_customer_mandate(
            result, tenant_id="t", customer_id="c", customer_actor_id="owner",
            advisor_actor_id="rep", assigned_advisor_id="rep", permission="rations.read", now=self.now,
        )
        self.assertEqual(decision.code, "MANDATE_REVOKED")
        self.assertFalse(decision.allowed)
        self.assertIs(result, revoke_customer_mandate(result, **dict(self.args, expected_version=3)))

    def test_wrong_identity_or_mandate(self):
        for key in ("tenant_id", "customer_id", "customer_actor_id", "expected_id"):
            for value in ("other", "unknown", " ", "rep"):
                with self.subTest(key=key, value=value), self.assertRaises(PermissionError):
                    revoke_customer_mandate(self.grant, **dict(self.args, **{key: value}))

    def test_stale_and_invalid_versions(self):
        for version in (1, 3, 2.0, True, None):
            with self.subTest(version=version), self.assertRaisesRegex(ValueError, "VERSION_CONFLICT"):
                revoke_customer_mandate(self.grant, **dict(self.args, expected_version=version))

    def test_expired_mandate_can_still_be_revoked(self):
        expired = replace(self.grant, valid_until=self.now)
        self.assertEqual(revoke_customer_mandate(expired, **self.args).revoked_at, self.now)

    def test_naive_server_timestamp_rejected(self):
        with self.assertRaises(ValueError):
            revoke_customer_mandate(self.grant, **dict(self.args, now=self.now.replace(tzinfo=None)))

    def withdraw(self, **overrides):
        args = dict(self.args, **overrides)
        del args["now"]
        return withdraw_mandate(self.db, self.store, **args)

    def prepare_store(self):
        self.db = MagicMock()
        self.store = MagicMock(spec=WithdrawalStore)
        self.store.load_for_update.return_value = self.grant
        self.store.append_revision.return_value = 1
        self.store.append_event.return_value = 1

    def test_scoped_lock_and_one_event_per_revision(self):
        self.prepare_store()
        result = self.withdraw()
        self.store.load_for_update.assert_called_once_with(self.db, "t", "c", "m")
        self.store.append_revision.assert_called_once_with(self.db, 2, result)
        session, event = self.store.append_event.call_args.args
        self.assertIs(session, self.db)
        self.assertEqual((event.action, event.actor_id, event.mandate_version),
                         ("mandate.revoke", "owner", 3))
        self.assertEqual(event.event_at, result.revoked_at)
        self.db.begin.return_value.__exit__.assert_called_once_with(None, None, None)
        self.store.load_for_update.return_value = result
        self.withdraw(expected_version=3)
        self.store.append_revision.assert_called_once()
        self.store.append_event.assert_called_once()

    def test_invalid_write_counts_abort_transaction(self):
        for method in ("append_revision", "append_event"):
            for count in (0, 2, True, None):
                with self.subTest(method=method, count=count):
                    self.prepare_store()
                    getattr(self.store, method).return_value = count
                    with self.assertRaises(RuntimeError):
                        self.withdraw()
                    self.assertIs(self.db.begin.return_value.__exit__.call_args.args[0], RuntimeError)
                    if method == "append_revision":
                        self.store.append_event.assert_not_called()

    def test_absent_or_foreign_mandate_never_writes(self):
        for current in (None, replace(self.grant, tenant_id="other")):
            self.prepare_store()
            self.store.load_for_update.return_value = current
            with self.assertRaisesRegex(PermissionError, "MANDATE_ACCESS_DENIED"):
                self.withdraw()
            self.store.append_revision.assert_not_called()
            self.store.append_event.assert_not_called()
