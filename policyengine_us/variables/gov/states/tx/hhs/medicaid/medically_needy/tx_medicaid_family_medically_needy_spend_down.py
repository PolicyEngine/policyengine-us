from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.medically_needy.tx_medicaid_family_medically_needy_income import (
    current_income,
)
from policyengine_us.variables.gov.states.tx.hhs.medicaid.medically_needy._family_budget import (
    tx_monthly_guideline,
)


class tx_medicaid_family_medically_needy_spend_down(Variable):
    value_type = float
    entity = Person
    label = "Texas medically needy monthly family spend down before medical bills"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-823",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-1113",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-130-medical-programs",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/c-1110-medical-information",
    )

    def formula(person, period, parameters):
        tx = parameters(period).gov.states.tx.hhs.medicaid
        p = tx.medically_needy.income_limit
        # The C-131.2 columns share a family-size axis and MAGI disregard.
        shared = tx.parent.income_limit
        size = person("medicaid_household_size", period.this_year)
        listed = min_(size, shared.max_household_size).astype(int)
        extra = size - listed
        standard = p.amount[listed] + extra * p.additional_person

        _, disregard = tx_monthly_guideline(person, period, parameters, size)
        income = current_income(person, period, parameters)
        return max_(np.round(income - standard - disregard, 2), 0)
