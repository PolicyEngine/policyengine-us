from policyengine_us.model_api import *


class de_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Delaware TANF gross earned income per person"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=6",
        # 2002 adopted plan, PDF pages 78 and 93
        "https://archive.regulations.delaware.gov/documents/December2002.pdf#page=78",
    )
    defined_for = StateCode.DE

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_2002_10_01(person, period, parameters):
        is_child = person("de_tanf_is_dependent_child", period)
        earnings = person("tanf_gross_earned_income", period)
        return where(is_child, 0, earnings)
