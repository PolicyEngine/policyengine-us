from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    family_total,
)


class wi_medicaid_family_medically_needy_deductible_income(Variable):
    entity = Person
    value_type = float
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.WI
    label = "Wisconsin BadgerCare Plus income for the family deductible"
    documentation = (
        "Keep the assistance group size but count income only from the "
        "applicant, their spouse and, for applicants under 19, their parents. "
        "When only an aggregate is reported, supply this amount separately "
        "if it differs from the income used for entry."
    )
    reference = (
        "https://www.emhandbooks.wisconsin.gov/bcplus/policyfiles/3/17/17.2.htm",
        "https://www.emhandbooks.wisconsin.gov/bcplus/policyfiles/3/17/17.3.htm",
    )

    def formula(person, period, parameters):
        # A verified aggregate cannot be broken into its members' incomes.
        if any(
            has_input_for_period(person.simulation, name, when)
            for name, when in (
                ("medicaid_family_medically_needy_income", period),
                ("medicaid_household_income_monthly", period),
                ("medicaid_household_income", period.this_year),
            )
        ):
            return person("medicaid_family_medically_needy_income", period)
        member = person("medicaid_household_income_member", period)
        income = family_total(person, period, parameters, member)
        deductions = person("medicaid_family_medically_needy_deductions", period)
        return max_(income - max_(deductions, 0), 0)
