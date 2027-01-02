from dataclasses import replace
from datetime import datetime, timezone
import unittest

from app.services.customer_mandate_policy import (
    feeding_mandate_receipt, issue_customer_mandate, revoke_customer_mandate,
)


class ReceiptTest(unittest.TestCase):
    def setUp(self):
        self.ctx = dict(tenant_id="t", customer_id="c", customer_actor_id="owner",
                        assigned_advisor_id="rep", now=datetime(2027, 1, 2, tzinfo=timezone.utc))
        self.grant = issue_customer_mandate(**self.ctx, selection=dict(
            advisor_id="rep", purpose="feeding_advice", confirmed=True,
            permissions=["rations.read"], valid_until="2027-02-01T01:00:00.123+01:00",
        ))

    def test_exact_portal_fields(self):
        self.assertEqual(feeding_mandate_receipt(self.grant, **self.ctx), dict(
            mandate_id=self.grant.mandate_id, mandate_version=1, advisor_id="rep",
            purpose="feeding_advice", status="active", permissions=["rations.read"],
            valid_until="2027-02-01T00:00:00.123Z",
        ))

    def test_no_expiry(self):
        receipt = feeding_mandate_receipt(replace(self.grant, valid_until=None), **self.ctx)
        self.assertIsNone(receipt["valid_until"])

    def test_identity_change(self):
        for key in ("tenant_id", "customer_id", "customer_actor_id", "assigned_advisor_id"):
            with self.subTest(key=key), self.assertRaises(PermissionError):
                feeding_mandate_receipt(self.grant, **dict(self.ctx, **{key: "other"}))

    def test_withdrawal_after_reassignment(self):
        ctx = self.ctx.copy()
        del ctx["assigned_advisor_id"]
        revoked = revoke_customer_mandate(self.grant, **ctx, expected_id=self.grant.mandate_id,
                                          expected_version=1)
        receipt = feeding_mandate_receipt(revoked, **ctx, assigned_advisor_id="new")
        self.assertEqual(receipt, dict(mandate_id=self.grant.mandate_id, mandate_version=2,
                                      advisor_id="rep", purpose="feeding_advice", status="revoked"))

    def test_expiry_must_round_trip_before_grant(self):
        for fraction in (".123001", ".0000001", ".999999"):
            with self.subTest(fraction=fraction), self.assertRaisesRegex(ValueError, "MANDATE_EXPIRY_INVALID"):
                issue_customer_mandate(**self.ctx, selection=dict(
                    advisor_id="rep", purpose="feeding_advice", confirmed=True,
                    permissions=["rations.read"], valid_until=f"2027-02-01T00:00:00{fraction}Z",
                ))

    def test_exact_milliseconds_with_trailing_zeros(self):
        grant = issue_customer_mandate(**self.ctx, selection=dict(
            advisor_id="rep", purpose="feeding_advice", confirmed=True,
            permissions=["rations.read"], valid_until="2027-02-01T00:00:00.120000Z",
        ))
        self.assertEqual(feeding_mandate_receipt(grant, **self.ctx)["valid_until"],
                         "2027-02-01T00:00:00.120Z")
