from policyengine_us.model_api import *


class is_child_disability_buy_in_for_medicaid(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Eligible for a child disability Medicaid buy-in in at least one month"
    documentation = (
        "Annual indicator for a child under the Family Opportunity Act before "
        "selection of the primary Medicaid category."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#cc",
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-107",
    )

    def formula_2026(person, period, parameters):
        states = person.household("state_code_str", period)
        if not np.isin(states, ["CO", "IA", "LA", "ND", "TX"]).any():
            return False
        return np.logical_or.reduce(
            [
                person("medicaid_child_buy_in_eligible", m)
                for m in period.get_subperiods(MONTH)
            ]
        )
