from policyengine_us.model_api import *


class medicaid_coverage_months_if_enrolled(Variable):
    value_type = int
    entity = Person
    label = "Months of Medicaid coverage if enrolled"
    definition_period = YEAR
    documentation = (
        "The annual model assumes a full year for categories without a "
        "monthly test. For Buy-In, count only eligible months purchased. "
        "A month with part-month spenddown coverage counts as one month. "
        "Use the category in each month when a worker changes pathways."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://www.law.cornell.edu/cfr/text/42/435.926",
        # 441 IAC 75.19, PDF pages 43-44.
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=43",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://medicaid.ms.gov/wp-content/uploads/2025/12/Title-23-Part-105-FCC-Budgeting-Chapters-Effective-12.01.25.pdf#page=12",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        buy_in = category == category.possible_values.WORKING_DISABLED_BUY_IN
        months = period.get_subperiods(MONTH)
        # Other routes are annual unless the caller reports a change. Keep
        # the aggregate budget shortcut when nobody needs a monthly switch.
        reported = any(
            has_input_for_period(person.simulation, name, m)
            for name in (
                "medicaid_category_monthly",
                "medicaid_covered_in_month_if_enrolled",
            )
            for m in months
        )
        reported = (
            reported or (person("medicaid_postpartum_renewal_month", period) > 0).any()
        )
        # Oregon protection can start or expire partway through the year.
        protected = person("or_medicaid_child_continuous_months", period)
        reported = reported or ((protected > 0) & (protected < MONTHS_IN_YEAR)).any()
        group = category.possible_values
        waiver = (
            hasattr(group, "TN_ECF_CHOICES_WORKING_DISABLED")
            and (category == group.TN_ECF_CHOICES_WORKING_DISABLED).any()
        )
        child = category == group.CHILD_DISABILITY_BUY_IN
        if not buy_in.any() and not child.any() and not waiver and not reported:
            needy = category == category.possible_values.MEDICALLY_NEEDY
            if not needy.any():
                return MONTHS_IN_YEAR
            # A separate child award can fill months outside spenddown.
            # Use monthly categories for the union so overlap counts once.
            if not (
                needy & person("is_child_disability_buy_in_for_medicaid", period)
            ).any():
                return where(
                    needy,
                    person("medicaid_medically_needy_coverage_months", period),
                    MONTHS_IN_YEAR,
                )
        return sum(
            person("medicaid_covered_in_month_if_enrolled", month) for month in months
        )
