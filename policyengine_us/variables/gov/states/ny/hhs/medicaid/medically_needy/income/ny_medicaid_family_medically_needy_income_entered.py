from policyengine_us.model_api import *


class ny_medicaid_family_medically_needy_income_entered(Variable):
    value_type = bool
    entity = Person
    label = (
        "Monthly New York family Medicaid countable family income explicitly reported"
    )
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant value."
