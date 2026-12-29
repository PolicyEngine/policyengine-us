from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tx.hhs.medicaid.medically_needy._family_budget import (
    tx_medically_needy_budget,
)


class tx_medicaid_family_medically_needy_income(Variable):
    value_type = float
    entity = Person
    label = "Texas medically needy family income before disregard and spend down"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.TX
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-1103",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-1107",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-1113",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-366-1111",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1350-calculating-household-income",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits",
    )

    def formula(person, period, parameters):
        return default_income(person, period, parameters)


def default_income(person, period, parameters):
    year = period.this_year
    # A-1341 step 3 applies regardless of age. The separate under-19
    # rule in A-1359.1 determines whether the parents' incomes count.
    in_parent_group = person("medicaid_claimed_by_parent_in_tax_unit", year) | (
        person("medicaid_non_filer_child_age_eligible", year)
        & person("medicaid_uses_non_filer_rules", year)
        & person("medicaid_in_parent_household", year)
    )
    excluded = in_parent_group & ~person("medicaid_person_is_required_to_file", year)
    income = where(excluded, 0, person("medicaid_magi_person", period))
    return max_(tx_medically_needy_budget(person, period, income, parameters), 0)


def current_income(person, period, parameters):
    amount = person("tx_medicaid_family_medically_needy_income", period)
    entered = person("tx_medicaid_family_medically_needy_income_entered", period)
    if not entered.any():
        return amount
    return where(entered, amount, default_income(person, period, parameters))
