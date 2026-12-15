"""Self-billing uses multi-param taxes, posted AP path, and does not commit halfway."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest

from app.core.exceptions import ValidationFailedError
from modules.agrar.services.tax_profile_service import (
    TRANSACTION_TYPE_SELF_BILLING,
    get_taxation_type_for_supplier,
    require_self_billing_agreement,
    resolve_self_billing_tax_code,
)


@pytest.fixture(autouse=True)
def _enable_dev_token():
    yield


def invoice(**kwargs):
    base = dict(
        id="sb_1",
        invoice_number="GS-test",
        vat_rate_percent=Decimal("7"),
        total_net_amount_eur=Decimal("100"),
        total_vat_amount_eur=Decimal("7"),
        total_gross_amount_eur=Decimal("107"),
        harvest_acceptance_id="ha-1",
        journal_entry_id=None,
        docflow_header_id=None,
        status="draft",
        taxation_type=None,
    )
    base.update(kwargs)
    return SimpleNamespace(**base)


def test_require_profile_hard_422_without_fallback():
    db = MagicMock()
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    with pytest.raises(ValidationFailedError, match="Steuerprofil"):
        get_taxation_type_for_supplier(db, "sup-1", "own", date(2026, 3, 1), require_profile=True)


def test_draft_allows_missing_profile_fallback_regular():
    db = MagicMock()
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    assert get_taxation_type_for_supplier(db, "sup-1", "own", date(2026, 3, 1), require_profile=False) == "regular"


def test_agreement_required():
    db = MagicMock()
    db.execute.return_value.first.return_value = (False,)
    with pytest.raises(ValidationFailedError, match="Selbstfakturierungsvereinbarung"):
        require_self_billing_agreement(db, "own", "sup-1")


def test_resolve_regular_ignores_zero_rate_keys():
    """Regular darf den Nullsatz-Schlüssel nicht greifen (sonst vat_rate_percent=0)."""
    db = MagicMock()
    db.execute.side_effect = [
        MagicMock(fetchall=MagicMock(return_value=[])),
        MagicMock(
            mappings=MagicMock(
                return_value=MagicMock(
                    all=MagicMock(
                        return_value=[
                            {
                                "code": "0",
                                "steuersatz": Decimal("0"),
                                "debit_account": None,
                                "expense_account": "3300",
                                "par_24_ustg": False,
                                "reverse_charge": False,
                            },
                            {
                                "code": "8",
                                "steuersatz": Decimal("7"),
                                "debit_account": "1571",
                                "expense_account": "3300",
                                "par_24_ustg": False,
                                "reverse_charge": False,
                            },
                        ]
                    )
                )
            )
        ),
    ]
    resolved = resolve_self_billing_tax_code(
        db,
        tenant_id="own",
        supplier_id="sup",
        taxation_type="regular",
        article_tax_class=None,
        transaction_type=TRANSACTION_TYPE_SELF_BILLING,
        delivery_date=date(2026, 6, 1),
    )
    assert resolved["tax_code"] == "8"
    assert resolved["rate"] == Decimal("7")


def test_resolve_ustg24_only_p24_keys():
    db = MagicMock()
    db.execute.side_effect = [
        MagicMock(fetchall=MagicMock(return_value=[])),  # properties
        MagicMock(
            mappings=MagicMock(
                return_value=MagicMock(
                    all=MagicMock(
                        return_value=[
                            {
                                "code": "8",
                                "steuersatz": Decimal("7"),
                                "debit_account": "1571",
                                "expense_account": "3300",
                                "par_24_ustg": False,
                                "reverse_charge": False,
                            },
                            {
                                "code": "24",
                                "steuersatz": Decimal("10.7"),
                                "debit_account": "1571",
                                "expense_account": "3300",
                                "par_24_ustg": True,
                                "reverse_charge": False,
                            },
                        ]
                    )
                )
            )
        ),
    ]
    resolved = resolve_self_billing_tax_code(
        db,
        tenant_id="own",
        supplier_id="sup",
        taxation_type="ustg24_flat_rate",
        article_tax_class=None,
        transaction_type=TRANSACTION_TYPE_SELF_BILLING,
        delivery_date=date(2026, 6, 1),
    )
    assert resolved["tax_code"] == "24"
    assert resolved["par_24_ustg"] is True



def test_lege_self_billing_beleg_rejects_non_positive_and_duplicate(monkeypatch):
    from app.core.exceptions import ConflictError
    from app.services import self_billing_docflow as df

    db = MagicMock()
    db.execute.return_value.scalar.return_value = "existing-doc"
    with pytest.raises(ConflictError, match="existiert bereits"):
        df.lege_self_billing_beleg_an(
            db,
            "own",
            supplier_id="sup",
            invoice_number="GS1",
            tax_code="8",
            net_amount=Decimal("10"),
            description="x",
            harvest_acceptance_id="ha-1",
            akteur="u",
        )

    db.execute.return_value.scalar.return_value = None
    with pytest.raises(ValidationFailedError, match="positiv"):
        df.lege_self_billing_beleg_an(
            db,
            "own",
            supplier_id="sup",
            invoice_number="GS1",
            tax_code="8",
            net_amount=Decimal("0"),
            description="x",
            harvest_acceptance_id=None,
            akteur="u",
        )



def test_resolve_rejects_unknown_transaction_and_empty_candidates():
    db = MagicMock()
    with pytest.raises(ValidationFailedError, match="Transaktionstyp"):
        resolve_self_billing_tax_code(
            db,
            tenant_id="own",
            supplier_id="sup",
            taxation_type="regular",
            article_tax_class=None,
            transaction_type="other",
            delivery_date=date(2026, 1, 1),
        )

    db.execute.side_effect = [
        MagicMock(fetchall=MagicMock(return_value=[])),
        MagicMock(mappings=MagicMock(return_value=MagicMock(all=MagicMock(return_value=[])))),
    ]
    with pytest.raises(ValidationFailedError, match="Kein gültiger"):
        resolve_self_billing_tax_code(
            db,
            tenant_id="own",
            supplier_id="sup",
            taxation_type="regular",
            article_tax_class="reduced",
            transaction_type=TRANSACTION_TYPE_SELF_BILLING,
            delivery_date=date(2026, 1, 1),
        )


def test_resolve_preferred_override_mismatch():
    db = MagicMock()
    db.execute.side_effect = [
        MagicMock(fetchall=MagicMock(return_value=[("agrar.self_billing.tax_code.regular", "99")])),
        MagicMock(
            mappings=MagicMock(
                return_value=MagicMock(
                    all=MagicMock(
                        return_value=[
                            {
                                "code": "8",
                                "steuersatz": Decimal("7"),
                                "debit_account": "1571",
                                "expense_account": "3300",
                                "par_24_ustg": False,
                                "reverse_charge": False,
                            }
                        ]
                    )
                )
            )
        ),
    ]
    with pytest.raises(ValidationFailedError, match="passt nicht"):
        resolve_self_billing_tax_code(
            db,
            tenant_id="own",
            supplier_id="sup",
            taxation_type="regular",
            article_tax_class=None,
            transaction_type=TRANSACTION_TYPE_SELF_BILLING,
            delivery_date=date(2026, 1, 1),
        )


def test_resolve_small_business_zero_and_reverse_charge_skipped():
    db = MagicMock()
    db.execute.side_effect = [
        MagicMock(fetchall=MagicMock(return_value=[])),
        MagicMock(
            mappings=MagicMock(
                return_value=MagicMock(
                    all=MagicMock(
                        return_value=[
                            {
                                "code": "RC",
                                "steuersatz": Decimal("19"),
                                "debit_account": "1576",
                                "expense_account": "3300",
                                "par_24_ustg": False,
                                "reverse_charge": True,
                            },
                            {
                                "code": "0",
                                "steuersatz": Decimal("0"),
                                "debit_account": None,
                                "expense_account": "3300",
                                "par_24_ustg": False,
                                "reverse_charge": False,
                            },
                        ]
                    )
                )
            )
        ),
    ]
    resolved = resolve_self_billing_tax_code(
        db,
        tenant_id="own",
        supplier_id="sup",
        taxation_type="small_business",
        article_tax_class=None,
        transaction_type=TRANSACTION_TYPE_SELF_BILLING,
        delivery_date=date(2026, 1, 1),
    )
    assert resolved["tax_code"] == "0"
    assert resolved["rate"] == Decimal("0")



def test_lege_self_billing_beleg_with_document_date(monkeypatch):
    from app.services import self_billing_docflow as df
    import app.services.docflow_create_command as create_cmd
    import app.services.docflow_service as dfs

    db = MagicMock()
    db.execute.return_value.scalar.return_value = None
    monkeypatch.setattr(create_cmd, "_apply_create", lambda service, anfrage, ctx: "doc-42")
    monkeypatch.setattr(dfs, "DocflowService", lambda *a, **k: MagicMock())

    doc_id = df.lege_self_billing_beleg_an(
        db,
        "own",
        supplier_id="sup",
        invoice_number="GS9",
        tax_code="8",
        net_amount=Decimal("12.5"),
        description="Test",
        harvest_acceptance_id=None,
        akteur="u",
        document_date=date(2024, 6, 15),
    )
    assert doc_id == "doc-42"
    db.flush.assert_called()
