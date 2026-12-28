from policyengine_us.model_api import *


class ok_tanf_earned_income_after_work_expense_person(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma TANF earned income after work expense per person"
    unit = USD
    definition_period = MONTH
    reference = "https://www.oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=8"
    defined_for = StateCode.OK

    def formula(person, period, parameters):
        gross_earned = person("ok_tanf_gross_earned_income_person", period)
        work_expense = person("ok_tanf_work_expense_person", period)
        return max_(gross_earned - work_expense, 0)

    def formula_2023_12_01(person, period, parameters):
        school_child = person("is_child", period.this_year) & person(
            "is_in_k12_school", period.this_year
        )
        after_work_expense = ok_tanf_earned_income_after_work_expense_person.formula(
            person, period, parameters
        )
        return where(school_child, 0, after_work_expense)
