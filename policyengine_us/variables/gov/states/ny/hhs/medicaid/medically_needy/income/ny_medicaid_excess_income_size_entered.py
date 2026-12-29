from policyengine_us.model_api import *


class ny_medicaid_excess_income_size_entered(Variable):
    value_type = bool
    entity = Person
    label = "Monthly New York family Medicaid family size explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant value."
