from policyengine_us.model_api import *


class id_tafi_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Idaho TAFI countable real estate equity in the eligibility month"
    documentation = (
        "Sum the assistance unit's available legal shares of nonexempt real "
        "estate equity, valuing each share after liens at a minimum of zero. "
        "The archived rule excludes the home, qualifying lots, temporarily "
        "unoccupied homes and property yielding a fair-market return. "
        "From July 2026, use the amount countable under DHW rules. "
        "For a child-only caretaker application, include only the child's share."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        # PDF pages 14–15
        "https://adminrules.idaho.gov/rules/2025%20Archive/16/160308.pdf#page=14",
        "https://healthandwelfare.idaho.gov/services-programs/financial-assistance/tafi-assistance-caretakers",
    )
