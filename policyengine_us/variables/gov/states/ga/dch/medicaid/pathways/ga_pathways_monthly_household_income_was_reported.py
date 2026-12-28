from policyengine_us.model_api import *


class ga_pathways_monthly_household_income_was_reported(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Whether the household reported Georgia Pathways household MAGI"
    hidden_input = True
    reference = "https://pamms.dhs.ga.gov/dfcs/medicaid/2195/"
