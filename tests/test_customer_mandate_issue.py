"""Explicit consent choices for feeding advice."""
from datetime import datetime, timezone
import unittest
from dataclasses import replace
from unittest.mock import MagicMock
from app.services.customer_mandate_audit import GrantStore, grant_feeding_mandate

from app.services.customer_mandate_policy import issue_customer_mandate


class MandateIssueTest(unittest.TestCase):
    def setUp(self):
        self.context = dict(tenant_id="t", customer_id="c", customer_actor_id="owner",
                            assigned_advisor_id="rep", now=datetime(2027, 1, 2, tzinfo=timezone.utc))
        self.selection = dict(advisor_id="rep", purpose="feeding_advice", confirmed=True,
                              permissions=["rations.read"], valid_until="2027-01-03T01:00:00+01:00")

    def issue(self, **changes):
        return issue_customer_mandate(**self.context, selection={**self.selection, **changes})

    def test_exact_choice_and_utc_expiry(self):
        grant = self.issue()
        self.assertEqual(grant.permissions, {"rations.read"})
        self.assertEqual(grant.valid_until, datetime(2027, 1, 3, tzinfo=timezone.utc))
        self.assertEqual((grant.mandate_version, grant.granted_by_actor_id), (1, "owner"))

    def test_no_implicit_ai_or_offers(self):
        rights = ["rations.read", "rations.calculate", "rations.drafts.write"]
        self.assertEqual(self.issue(permissions=rights).permissions, set(rights))
        with self.assertRaises(PermissionError):
            self.issue(permissions=rights + ["offers.personalized"])
        offer = self.issue(purpose="personalized_offers", permissions=["offers.personalized"])
        self.assertEqual(offer.permissions, {"offers.personalized"})

    def test_assignment_changed_or_self_grant(self):
        with self.assertRaises(PermissionError):
            self.issue(advisor_id="former")
        self.context["assigned_advisor_id"] = "owner"
        with self.assertRaises(PermissionError):
            self.issue(advisor_id="owner")

    def test_no_payload_identity_or_implicit_confirmation(self):
        for key in ("tenant_id", "customer_id", "customer_actor_id", "mandate_version"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.issue(**{key: "x"})
        for value in (1, False, "true", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.issue(confirmed=value)

    def test_incomplete_or_duplicate_rights(self):
        for rights in ([], ["rations.read"] * 2, ["rations.calculate"],
                       ["rations.read", "rations.ai.advice"], ["rations.drafts.write"], [{}]):
            with self.subTest(rights=rights), self.assertRaises(ValueError):
                self.issue(permissions=rights)

    def test_expiry_must_be_future_and_aware(self):
        for value in ("2027-01-02T00:00:00+00:00", "2027-01-03", True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.issue(valid_until=value)


class GrantTransactionTest(unittest.TestCase):
    def setUp(self):
        self.db = MagicMock()
        self.store = MagicMock(spec=GrantStore)
        self.store.lock_assignment.return_value = "rep"
        self.store.append_revision.return_value = 1
        self.store.append_event.return_value = 1
        self.store.load_for_update.side_effect = lambda *_: self.store.append_revision.call_args.args[2]

    def grant(self):
        return grant_feeding_mandate(
            self.db, self.store, tenant_id="t", customer_id="c", customer_actor_id="owner",
            selection=dict(advisor_id="rep", purpose="feeding_advice", confirmed=True,
                           permissions=["rations.read"], valid_until=None),
        )

    def test_receipt_and_event_reference_same_revision(self):
        result = self.grant()
        self.store.lock_assignment.assert_called_once_with(self.db, "t", "c", "owner")
        event = self.store.append_event.call_args.args[1]
        self.assertEqual((event.action, event.actor_id, event.mandate_id, event.mandate_version),
                         ("mandate.grant", "owner", result["mandate_id"], 1))
        self.store.load_for_update.assert_called_once_with(self.db, "t", "c", event.mandate_id)
        self.db.begin.return_value.__exit__.assert_called_once_with(None, None, None)

    def test_stale_assignment_never_writes(self):
        for advisor in (None, "other"):
            self.store.lock_assignment.return_value = advisor
            with self.assertRaises(PermissionError):
                self.grant()
        self.store.append_revision.assert_not_called()

    def test_duplicate_grant_never_audited_as_success(self):
        self.store.append_revision.return_value = 0
        with self.assertRaisesRegex(RuntimeError, "REVISION_WRITE_FAILED"):
            self.grant()
        self.store.append_event.assert_not_called()

    def test_audit_failure_exits_transaction_with_error(self):
        self.store.append_event.return_value = True
        with self.assertRaisesRegex(RuntimeError, "AUDIT_WRITE_FAILED"):
            self.grant()
        self.assertIs(self.db.begin.return_value.__exit__.call_args.args[0], RuntimeError)

    def test_changed_customer_rejected(self):
        self.store.load_for_update.side_effect = lambda *_: replace(
            self.store.append_revision.call_args.args[2], customer_id="other")
        with self.assertRaisesRegex(RuntimeError, "REVISION_MISMATCH"):
            self.grant()

    def test_commit_failure_propagates(self):
        self.db.begin.return_value.__exit__.side_effect = RuntimeError("commit failed")
        with self.assertRaisesRegex(RuntimeError, "commit failed"):
            self.grant()
