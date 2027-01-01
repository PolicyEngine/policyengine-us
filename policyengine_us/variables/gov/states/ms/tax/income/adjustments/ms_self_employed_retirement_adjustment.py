from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.tax.income.adjustments._business_owner import (
    owner_share_of_tax_unit_amount,
)


class ms_self_employed_retirement_adjustment(Variable):
    value_type = float
    entity = Person
    label = "Mississippi self-employed retirement plan adjustment"
    unit = USD
    documentation = (
        "Each person's own self-employed SEP, SIMPLE and qualified plan "
        "deduction (Form 80-105 line 51). The head's and spouse's own amounts "
        "take priority and determine their shares proportionally. Without own "
        "amounts, the spouse whose business earnings cover it takes the whole "
        "deduction if they are the only possible owner. Otherwise each takes half."
    )
    definition_period = YEAR
    reference = (
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80100251%202.pdf#page=12",
        "https://www.dor.ms.gov/sites/default/files/tax-forms/individual/80105228.pdf#page=2",
    )
    defined_for = StateCode.MS

    def formula(person, period, parameters):
        return owner_share_of_tax_unit_amount(
            person,
            period,
            "self_employed_pension_contribution_ald",
            "self_employed_pension_contribution_ald_person",
            "self_employed_pension_earned_income",
            "self_employed_pension_plan_business",
            "ALL",
            [
                "self_employed_pension_contributions",
                "self_employed_pension_contributions_desired",
            ],
        )
