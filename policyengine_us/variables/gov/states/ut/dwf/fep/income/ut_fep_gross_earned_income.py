from policyengine_us.model_api import *


class ut_fep_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Gross countable earned income for Utah FEP"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/b20180515.pdf#page=136",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/400_Income_Standards/"
        "401-1_Income_of_Children_-_Financial.htm",
    )
    defined_for = StateCode.UT

    def formula(person, period, parameters):
        return person("ut_fep_gross_earned_income_person", period)

    def formula_2018_08_31(person, period, parameters):
        earnings = person("ut_fep_gross_earned_income_person", period)
        child = person("ut_fep_child_for_income", period)
        required_activity = person("ut_fep_child_in_required_activity", period)
        return where(child & required_activity, 0, earnings)
