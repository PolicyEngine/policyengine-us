from policyengine_us.model_api import *


class ny_529_plan_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York 529 plan contribution subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        # New York Tax Law § 612(c)(32)
        "https://www.nysenate.gov/legislation/laws/TAX/612",
        "https://www.tax.ny.gov/pdf/2025/inc/it201i_2025.pdf#page=10",
    )
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.ny.tax.income.agi.subtractions.plan_529_contributions
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        cap = p.cap[filing_status]
        return min_(contributions, cap)
