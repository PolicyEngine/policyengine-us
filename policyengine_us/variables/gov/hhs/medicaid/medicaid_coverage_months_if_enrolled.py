from policyengine_us.model_api import *


class medicaid_coverage_months_if_enrolled(Variable):
    value_type = int
    entity = Person
    label = "Months of coverage if enrolled in the selected Medicaid category"
    definition_period = YEAR
    documentation = (
        "The annual model assumes a full year for categories without a "
        "monthly test. For Buy-In, count only eligible months purchased. "
        "A month with part-month spenddown coverage counts as one month. "
        "The annual category priority and Medicaid take-up decision still "
        "apply to the year as a whole."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://medicaid.ms.gov/wp-content/uploads/2025/12/Title-23-Part-105-FCC-Budgeting-Chapters-Effective-12.01.25.pdf#page=12",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        buy_in = category == category.possible_values.WORKING_DISABLED_BUY_IN
        months = np.full(category.shape, MONTHS_IN_YEAR, dtype=int)
        if buy_in.any():
            purchased = sum(
                person("is_working_disabled_buy_in_for_medicaid_monthly", month)
                & person("takes_up_medicaid_buy_in", month)
                for month in period.get_subperiods(MONTH)
            )
            months = where(buy_in, purchased, months)
        medically_needy = category == category.possible_values.MEDICALLY_NEEDY
        if medically_needy.any():
            spenddown = person("medicaid_medically_needy_coverage_months", period)
            months = where(medically_needy, spenddown, months)
        return months
