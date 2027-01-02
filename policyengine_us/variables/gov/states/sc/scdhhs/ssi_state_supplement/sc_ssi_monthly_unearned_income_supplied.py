from policyengine_us.model_api import *


class sc_ssi_monthly_unearned_income_supplied(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Monthly SSI marital unearned income supplied for South Carolina OSS"
