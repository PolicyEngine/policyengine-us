from policyengine_us.model_api import *


class medicaid_household_income_monthly(Variable):
    value_type = float
    entity = Person
    label = "Monthly MAGI income of the applicant's Medicaid household"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Enter the applicant's current household income for a month when "
        "known, after applicable disregards. Otherwise the spenddown budget "
        "spreads annual Medicaid household MAGI evenly."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.603#h"

    def formula(person, period, parameters):
        return person("medicaid_household_income", period)


def current_medicaid_household_income(person, period):
    """Keep the annual fallback for applicants omitted from a monthly input."""
    income = person("medicaid_household_income_monthly", period)
    entered = person("medicaid_household_income_monthly_entered", period)
    if not entered.any():
        return income
    return where(entered, income, person("medicaid_household_income", period))
