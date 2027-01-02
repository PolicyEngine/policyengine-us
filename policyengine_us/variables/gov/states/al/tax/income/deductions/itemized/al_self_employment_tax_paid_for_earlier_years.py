from policyengine_us.model_api import *


class al_self_employment_tax_paid_for_earlier_years(Variable):
    value_type = float
    entity = TaxUnit
    label = "Self-employment tax the filers paid this year for earlier years"
    documentation = (
        "Alabama's Schedule A, line 6, deducts the federal self-employment tax "
        "that the filers paid during the year for the year before or earlier "
        "ones. Enter the total for both spouses, even if it is zero. Exclude "
        "payments made before moving to Alabama. -1 means "
        "not entered. Then the tax on this year's business income stands in."
    )
    unit = USD
    definition_period = YEAR
    default_value = -1
    reference = (
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=19"
    )

    def formula(tax_unit, period, parameters):
        return -1
