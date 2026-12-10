from policyengine_us.model_api import *


class mo_ssp_receives_other_personal_expense_funds(Variable):
    value_type = bool
    entity = Person
    label = "Receives personal-expense funds from another state or federal program"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = "https://revisor.mo.gov/main/OneSection.aspx?section=208.030"
