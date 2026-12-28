from policyengine_us.model_api import *


class ga_pathways_monthly_household_income_reported_value(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    unit = USD
    label = "Reported Georgia Pathways household MAGI"
    hidden_input = True
    reference = "https://pamms.dhs.ga.gov/dfcs/medicaid/2195/"
