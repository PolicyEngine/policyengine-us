from policyengine_us.model_api import *


class medicaid_family_medically_needy_income_limit_entered(Variable):
    value_type = bool
    entity = Person
    label = "Family Medicaid monthly income limit explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes an applicant's report from a missing monthly value."
