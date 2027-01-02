"""Explicit consent choices for feeding advice."""
from datetime import datetime, timezone
import unittest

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
