from policyengine_us.model_api import *


class il_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "Illinois Temporary Assistance for Needy Families (TANF) care deduction"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15234",  # PM 08-01-02-d
        "https://www.dhs.state.il.us/page.aspx?item=15235",  # WAG 08-01-02-d
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.tanf.income.child_care_deduction
        person = spm_unit.members
        incapacitated_adult = person("is_adult", period.this_year) & person(
            "is_incapable_of_self_care", period.this_year
        )
        care_expenses = where(
            incapacitated_adult,
            person("care_expenses", period, options=[DIVIDE]),
            person("il_tanf_qualifying_childcare_expenses", period),
        )
        age = person("monthly_age", period)
        return spm_unit.sum(min_(max_(care_expenses, 0), p.calc(age)))
