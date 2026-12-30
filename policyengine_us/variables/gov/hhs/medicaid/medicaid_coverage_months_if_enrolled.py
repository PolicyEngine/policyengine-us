from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.transitional.medicaid_transitional_coverage_fraction import (
    transitional_months,
)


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
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        # PDF pages 33-35,42,53
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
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
        waiver = category == group.TN_ECF_CHOICES_WORKING_DISABLED
        family = transitional_months(person, period)
        child = (category == group.CHILD_DISABILITY_BUY_IN) | (
            category == group.CHILD_HOME_CARE
        )
        if not buy_in.any() and not child.any() and not waiver.any() and not reported:
            needy = category == category.possible_values.MEDICALLY_NEEDY
            if not needy.any():
                return MONTHS_IN_YEAR
            # Family spenddown starts only after transitional coverage ends.
            # The alternative full-year SSI budget is capped at twelve months.
            if not (
                needy & person("is_child_disability_buy_in_for_medicaid", period)
            ).any():
                return where(
                    needy,
                    min_(
                        person("medicaid_medically_needy_coverage_months", period)
                        + family,
                        MONTHS_IN_YEAR,
                    ),
                    MONTHS_IN_YEAR,
                )
        # Count initial family months once. An unpurchased Buy-In offer
        # still uses the separate part-year family calculation.
        total = 0
        later = 0
        for month in months:
            current = person("medicaid_covered_in_month_if_enrolled", month)
            total += current
            later += current & (month.start.month > family)
        return where(
            (buy_in & (total > 0)) | (category == group.MEDICALLY_NEEDY) | waiver,
            family + later,
            total,
        )
