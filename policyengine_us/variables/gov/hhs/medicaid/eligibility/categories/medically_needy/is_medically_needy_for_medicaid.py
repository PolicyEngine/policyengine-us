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
        "https://www.medicaid.gov/CHIP/Downloads/RI-22-0025.pdf#page=4",
        "https://webserver.rilegislature.gov/Statutes/TITLE42/42-12.3/42-12.3-3.htm",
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
        # Match the annual enrollment decision. A qualifying caretaker
        # budget alone does not transfer a retained Rhode Island CHIP
        # pregnancy to Medicaid. Keep the budget for a later determination.
        retained_chip = person(
            "ri_chip_postpartum_eligible", period.first_month
        ) & person("takes_up_chip_if_eligible", period)
        return (months > 0) & not_in_other_pathway & ~retained_chip
