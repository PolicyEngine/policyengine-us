from policyengine_us.model_api import *


class sc_ssi_monthly_income_supplied(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Legacy monthly SSI countable income supplied for South Carolina OSS"
