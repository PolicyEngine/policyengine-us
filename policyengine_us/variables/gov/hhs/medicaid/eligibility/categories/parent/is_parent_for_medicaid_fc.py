from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_income_level import (
    medicaid_income_eligible,
)
from policyengine_us.variables.gov.states.ga.dch.medicaid.ga_medicaid_parent_income_limit import (
    ga_parent_limit_for_month,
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
    if not parameters(month).gov.states.ga.dch.medicaid.pathways.in_effect:
        return medicaid_income_eligible(person, year, parameters, limit)
    # DFCS §§2162 and 2195 use the same prospective budget for the two routes.
    use_budget = person.household("state_code", year) == StateCode.GA
    if not use_budget.any():
        return medicaid_income_eligible(person, year, parameters, limit)
    if month != year.get_subperiods(MONTH)[-1] and not has_input_for_period(
        person.simulation, "medicaid_parent_income_limit", year
    ):
        limit = where(
            use_budget, ga_parent_limit_for_month(person, month, parameters), limit
        )
    eligible = medicaid_income_eligible(person, year, parameters, limit)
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
