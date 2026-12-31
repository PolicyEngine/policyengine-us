from policyengine_us.model_api import *


class de_tanf_gross_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF gross income"
    unit = USD
    definition_period = MONTH
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=6"
    defined_for = StateCode.DE

    adds = ["de_tanf_gross_earned_income", "de_tanf_gross_unearned_income"]
