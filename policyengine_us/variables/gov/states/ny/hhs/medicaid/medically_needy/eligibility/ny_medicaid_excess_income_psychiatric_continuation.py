from policyengine_us.model_api import *


class ny_medicaid_excess_income_psychiatric_continuation(Variable):
    value_type = bool
    entity = Person
    label = "Continues inpatient psychiatric treatment started before the New York Medicaid child age limit"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-360-3.3"
