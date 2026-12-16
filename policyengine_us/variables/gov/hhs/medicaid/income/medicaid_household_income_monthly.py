from policyengine_us.model_api import *


class medicaid_household_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "Monthly MAGI income of the applicant's Medicaid household"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Enter the applicant's current household income for a month when "
        "known. Otherwise spread annual Medicaid household MAGI evenly."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.603#h"

    def formula(person, period, parameters):
        return person("medicaid_household_income", period)
