from policyengine_us.model_api import *


class in_ssp_rcap_reported_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP reported monthly unearned income"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=4"
    unit = USD
    documentation = "Monthly amount before exemptions, excluding federal SSI. A negative value selects the annual estimate."
    default_value = -1
