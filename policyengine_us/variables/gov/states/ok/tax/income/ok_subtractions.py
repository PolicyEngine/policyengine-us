from policyengine_us.model_api import *


class ok_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma AGI subtractions from federal AGI"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2021/511-Pkt-2021.pdf#page=16",
        # 2025 Form 511 instructions, Schedule 511-A
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=16",
        # 2026 Form 511 instructions, Schedule 511-A
        # PDF pages 14-16
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=14",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ok.tax.income.agi.subtractions
        total_subtractions = add(tax_unit, period, p.subtractions)
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
