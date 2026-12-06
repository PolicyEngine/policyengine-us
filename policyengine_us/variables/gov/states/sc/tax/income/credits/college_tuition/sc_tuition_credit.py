from policyengine_us.model_api import *


class sc_tuition_credit(Variable):
    value_type = float
    entity = Person
    label = "South Carolina tuition tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.scstatehouse.gov/code/t12c006.php",
        "https://dor.sc.gov/sites/dor/files/forms/I319_2025.pdf#page=2",
    )
    defined_for = "sc_tuition_credit_eligible"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sc.tax.income.credits.college_tuition
        tuition = person("qualified_tuition_expenses", period)
        return min_(tuition * p.rate, p.max_amount)
