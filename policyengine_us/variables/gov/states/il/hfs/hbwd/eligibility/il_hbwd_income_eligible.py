from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.hfs._yearly_countable_income import (
    MONTH_TO_YEAR_CENTS,
    use_entered_amount,
    yearly_countable_income,
)


class il_hbwd_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Illinois Health Benefits for Workers with Disabilities income eligible"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://hfs.illinois.gov/medicalprograms/hbwd/eligibility.html",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.il.hfs.hbwd.eligibility
        earned, other = yearly_countable_income(
            person, period, parameters, senior=False
        )
        # Section 120.510(f) counts the unit's income.
        stored = person.spm_unit("il_hbwd_countable_income", period).astype(float)
        income = use_entered_amount(
            person.spm_unit.sum(earned + other), stored * MONTH_TO_YEAR_CENTS
        )
        fpg = person.spm_unit("spm_unit_fpg", period.this_year).astype(float)
        return income <= fpg * p.income.limit * 100
