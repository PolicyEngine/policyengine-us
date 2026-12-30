from policyengine_us.model_api import *


class medicaid_household_income_monthly_entered(Variable):
    value_type = bool
    entity = Person
    label = "Monthly Medicaid household income explicitly reported"
    definition_period = MONTH
    documentation = "Distinguishes a reported zero from a missing applicant amount."
