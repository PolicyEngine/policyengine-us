from policyengine_us.model_api import *


class sc_ssi_annual_income_supplied(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Legacy annual SSI countable income supplied for South Carolina OSS"
