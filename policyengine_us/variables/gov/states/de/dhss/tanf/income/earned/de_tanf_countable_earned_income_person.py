from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.income.earned.de_tanf_earned_income_disregard_month import (
    FLAT_DISREGARD_MONTHS,
    FULL_DISREGARD_MONTHS,
)


class de_tanf_countable_earned_income_person(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF countable earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=5",
        "https://dhss.delaware.gov/wp-content/uploads/sites/2/dss/pdf/detanfstateplan2017.pdf#page=6",
    )
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.income.deductions
        gross_earned = person("tanf_gross_earned_income", period)
        after_work_expense = max_(gross_earned - p.work_expense, 0)
        month = person("de_tanf_earned_income_disregard_month", period)
        flat_applies = month <= FULL_DISREGARD_MONTHS + FLAT_DISREGARD_MONTHS
        after_thirty = max_(
            after_work_expense - p.earned_income_disregard.flat * flat_applies, 0
        )
        one_third_applies = month <= FULL_DISREGARD_MONTHS
        return after_thirty * (
            1 - p.earned_income_disregard.percentage * one_third_applies
        )
