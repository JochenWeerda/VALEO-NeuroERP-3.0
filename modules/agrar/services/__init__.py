"""
Agrar Services Module.

Services für Ernte-Annahme, Berechnungen, Qualitätsprotokolle, Tagespreise und Self-Billing.
"""

from modules.agrar.services.drying_rule_engine import (
    compute_settlement,
    ComputeSettlementInput,
    ComputeSettlementResult,
    DryingRuleRepository,
)
from modules.agrar.services.harvest_calculator import (
    calculate_harvest_settlement,
    HarvestCalculationInput,
    HarvestCalculationResult,
    HarvestPositionResult,
)
from modules.agrar.services.quality_protocol_service import (
    create_quality_protocol,
    update_quality_protocol,
    finalize_quality_protocol,
    import_from_csv,
    import_from_json,
    get_latest_protocol,
    QualityProtocol,
    QualityProtocolCreate,
    QualityProtocolUpdate,
    QualityProtocolRepository,
)
from modules.agrar.services.daily_price_service import (
    get_price_for_date,
    create_daily_price,
    bulk_import_prices,
    get_price_history,
    DailyPrice,
    DailyPriceCreate,
    DailyPriceFilter,
    DailyPriceRepository,
)
from modules.agrar.services.tax_profile_service import get_taxation_type_for_supplier
from modules.agrar.services.partie_service import (
    generate_lot_number,
    create_harvest_acceptance_lines,
)
from modules.agrar.services.price_adjustment_service import (
    apply_price_adjustments,
    calculate_price_adjustment,
)
__all__ = [
    # Drying Rule Engine
    "compute_settlement",
    "ComputeSettlementInput",
    "ComputeSettlementResult",
    "DryingRuleRepository",
    # Harvest Calculator
    "calculate_harvest_settlement",
    "HarvestCalculationInput",
    "HarvestCalculationResult",
    "HarvestPositionResult",
    # Quality Protocol Service
    "create_quality_protocol",
    "update_quality_protocol",
    "finalize_quality_protocol",
    "import_from_csv",
    "import_from_json",
    "get_latest_protocol",
    "QualityProtocol",
    "QualityProtocolCreate",
    "QualityProtocolUpdate",
    "QualityProtocolRepository",
    # Daily Price Service
    "get_price_for_date",
    "create_daily_price",
    "bulk_import_prices",
    "get_price_history",
    "DailyPrice",
    "DailyPriceCreate",
    "DailyPriceFilter",
    "DailyPriceRepository",
    # Tax Profile Service
    "get_taxation_type_for_supplier",
    # Partie Service
    "generate_lot_number",
    "create_harvest_acceptance_lines",
    # Price Adjustment Service
    "apply_price_adjustments",
    "calculate_price_adjustment",
]
