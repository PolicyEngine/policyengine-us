from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)


class is_parent_for_medicaid_fc(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid parent financial criteria"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.110",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2162/",
    )

    def formula(person, period, parameters):
        # Annual coverage uses the same December budget as Georgia Pathways.
        return meets_parent_income_test(
            person, period.get_subperiods(MONTH)[-1], parameters
        )


def meets_parent_income_test(person, month, parameters):
    year = month.this_year
    limit = person("medicaid_parent_income_limit", year)
    eligible = medicaid_income_eligible(person, year, parameters, limit)
    if not parameters(month).gov.states.ga.dch.medicaid.pathways.in_effect:
        return eligible
    # DFCS §§2162 and 2195 use the same prospective budget for the two routes.
    use_budget = person.household("state_code", year) == StateCode.GA
    if not use_budget.any():
        return eligible
    name = "ga_pathways_monthly_household_income"
    if not has_input_for_period(person.simulation, name, month):
        use_budget = use_budget & person(
            "ga_pathways_monthly_household_income_was_reported", month
        )
    if not use_budget.any():
        return eligible
    prospective = medicaid_income_eligible(
        person, year, parameters, limit, monthly_income=person(name, month)
    )
    return where(use_budget, prospective, eligible)
