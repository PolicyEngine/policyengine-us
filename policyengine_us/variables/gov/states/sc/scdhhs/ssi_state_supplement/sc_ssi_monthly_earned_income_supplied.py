from policyengine_us.model_api import *


class sc_ssi_monthly_earned_income_supplied(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Monthly SSI marital earned income supplied for South Carolina OSS"
