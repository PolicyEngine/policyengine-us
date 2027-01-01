from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.tax.income.adjustments._business_owner import (
    owner_share_of_tax_unit_amount,
)


class ms_self_employed_health_insurance_adjustment(Variable):
    value_type = float
    entity = Person
    label = "Mississippi self-employed health insurance adjustment"
    unit = USD
    documentation = (
        "Each person's own self-employed health insurance deduction (Form "
        "80-105 line 58). The head's and spouse's own amounts take priority "
        "and determine their shares proportionally. Without own amounts, "
        "the spouse whose business earnings cover it takes the whole deduction "
        "if they are the only possible owner. Otherwise each takes half."
    )
    definition_period = YEAR
    reference = (
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100251%202.pdf#page=13",
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80105228.pdf#page=2",
    )
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        return owner_share_of_tax_unit_amount(
            person,
            period,
            "self_employed_health_insurance_ald",
            "self_employed_health_insurance_ald_person",
            "self_employed_health_insurance_earned_income_limit",
            "self_employed_health_insurance_plan_business",
            "UNSPECIFIED",
            [
                "self_employed_health_insurance_premiums",
                "self_employed_long_term_care_premiums",
            ],
        )
