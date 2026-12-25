from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    magi_household_income,
)


class individual_shared_responsibility_household_income(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Individual shared responsibility household income"
    documentation = "Section 5000A(c)(4) counts modified AGI for filers and required dependents, excluding untaxed Social Security."
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleD-chap48-sec5000A.htm",
    )

    def formula_2015_01_01(tax_unit, period, parameters):
        additions = [
            name
            for name in parameters(period).gov.hhs.medicaid.income.modification
            if name != "tax_exempt_social_security"
        ]
        return magi_household_income(tax_unit, period, parameters, additions=additions)
