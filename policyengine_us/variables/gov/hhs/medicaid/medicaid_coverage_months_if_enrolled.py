from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.transitional.medicaid_transitional_coverage_fraction import (
    transitional_months,
)


class medicaid_coverage_months_if_enrolled(Variable):
    value_type = int
    entity = Person
    label = "Months of coverage if enrolled in the selected Medicaid category"
    definition_period = YEAR
    documentation = (
        "The annual model assumes a full year for categories without a "
        "monthly test. Buy-In adds purchased months after family coverage. "
        "A month with part-month spenddown coverage counts as one month. "
        "The annual category priority and Medicaid take-up decision still "
        "apply to the year as a whole."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://uscode.house.gov/us/usc/t42/s1396r-6/",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        # PDF pages 33-35,42,53
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        buy_in = category == category.possible_values.WORKING_DISABLED_BUY_IN
        months = np.full(category.shape, MONTHS_IN_YEAR, dtype=int)
        if buy_in.any():
            purchased = np.zeros_like(months)
            for month in period.get_subperiods(MONTH):
                purchased = purchased + (
                    person("is_working_disabled_buy_in_for_medicaid_monthly", month)
                    & person("takes_up_medicaid_buy_in", month)
                )
            # With no purchase, the separate part-year family route applies.
            covered = where(
                purchased > 0, purchased + transitional_months(person, period), 0
            )
            months = where(buy_in, covered, months)
        medically_needy = category == category.possible_values.MEDICALLY_NEEDY
        if medically_needy.any():
            spenddown = person("medicaid_medically_needy_coverage_months", period)
            # Family spenddown excludes months already covered by the extension.
            covered = min_(
                spenddown + transitional_months(person, period), MONTHS_IN_YEAR
            )
            months = where(medically_needy, covered, months)
        return months
