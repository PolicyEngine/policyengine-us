from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.housing.tenure_type import (
    TenureType,
)


class il_scretd_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Illinois Senior Citizens Real Estate Tax Deferral eligibility"
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://www.ilga.gov/documents/legislation/ilcs/documents/032000300K2.htm",
        "https://tax.illinois.gov/research/publications/pio-64.html",
    )

    def formula(tax_unit, period, parameters):
        age_eligible = add(tax_unit, period, ["il_scretd_age_eligible"]) > 0
        income_eligible = tax_unit("il_scretd_income_eligible", period)
        # 320 ILCS 30/2(a) and (f) require an owned, qualifying homestead.
        # Tenure proxies ownership; occupancy history, insurance, title
        # details and delinquent tax restrictions are not modeled.
        tenure = tax_unit.household("tenure_type", period)
        owns_home = (tenure == TenureType.OWNED_OUTRIGHT) | (
            tenure == TenureType.OWNED_WITH_MORTGAGE
        )
        return age_eligible & income_eligible & owns_home
