from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.income.earned.de_tanf_earned_income_disregard_month import (
    effective_month,
)


class de_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/detanfstateplan2017.pdf#page=6",
    )
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        # Per DSSM 4008 / State Plan Exhibit 1 Step 3, subtract from each earner:
        # 1. $90 standard work expense
        # 2. $30 flat disregard, for 12 months
        # 3. 1/3 of the remainder, for the first 4 of those months
        p = parameters(period).gov.states.de.dhss.tanf.income.deductions
        disregard = p.earned_income_disregard
        month = effective_month(person, period, parameters)
        gross_earned = person("de_tanf_gross_earned_income", period)

        allowed = ~person("de_tanf_earned_income_disregard_denied", period)
        after_work_expense = max_(gross_earned - p.work_expense * allowed, 0)
        flat = disregard.flat * allowed * (month <= disregard.flat_months)
        after_flat = max_(after_work_expense - flat, 0)
        rate = disregard.percentage * allowed * (month <= disregard.percentage_months)
        return after_flat * (1 - rate)
