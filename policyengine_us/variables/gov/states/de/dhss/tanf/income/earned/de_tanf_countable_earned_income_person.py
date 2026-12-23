from policyengine_us.model_api import *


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
        gross_earned = person("de_tanf_gross_earned_income", period)
        month = person("de_tanf_earned_income_disregard_month", period)
        allowed = ~person("de_tanf_earned_income_disregard_denied", period)

        after_work_expense = max_(gross_earned - p.work_expense * allowed, 0)
        disregard = p.earned_income_disregard
        after_flat = max_(
            after_work_expense - disregard.flat * (allowed & (month <= 12)), 0
        )
        # Apply the exact fraction to the remainder and retain fractional dollars.
        return after_flat * (1 - disregard.percentage * (allowed & (month <= 4)))
