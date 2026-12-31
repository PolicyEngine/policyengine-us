from policyengine_us.model_api import *


class is_medically_needy_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Medically needy"
    documentation = (
        "Meets a medically needy budget in at least one month and does "
        "not qualify through a higher-priority Medicaid pathway."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.301",
        "https://www.law.cornell.edu/cfr/text/42/435.831",
    )

    def formula(person, period, parameters):
        ma = parameters(period).gov.hhs.medicaid
        months = person("medicaid_medically_needy_coverage_months", period)
        other_categories = [
            category
            for category in ma.eligibility.categories.covered
            if category
            not in (
                "is_medically_needy_for_medicaid",
                "is_transitional_for_medicaid",
            )
        ]
        not_in_other_pathway = add(person, period, other_categories) == 0
        return (months > 0) & not_in_other_pathway
