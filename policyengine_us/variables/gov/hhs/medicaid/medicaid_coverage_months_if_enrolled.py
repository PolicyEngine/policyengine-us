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
        "monthly test. A working disabled Buy-In covers its eligible months "
        "after any family Medicaid months. Section 1619 status that doesn't "
        "fill the year covers its own months. The annual category priority and "
        "Medicaid take-up decision still apply to the year as a whole."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396r-6/",
        "https://uscode.house.gov/us/usc/t42/s1382h/#b",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        # PDF pages 33-35,42,53
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
    )

    def formula(person, period, parameters):
        category = person("medicaid_category", period)
        categories = category.possible_values
        buy_in = category == categories.WORKING_DISABLED_BUY_IN
        # ADD counts the months. A plain yearly read returns December alone.
        section_1619_months = person(
            "keeps_medicaid_under_section_1619", period, options=[ADD]
        )
        part_year_1619 = (
            (category == categories.SSI_RECIPIENT)
            & (section_1619_months > 0)
            & ~person("is_ssi_recipient_for_medicaid", period)
            & ~person("is_pa_ssp_only_for_medicaid", period)
        )
        if not (buy_in | part_year_1619).any():
            return np.full(category.shape, MONTHS_IN_YEAR)
        months = where(
            buy_in,
            person(
                "is_working_disabled_buy_in_for_medicaid_monthly", period, options=[ADD]
            ),
            section_1619_months,
        )
        return where(
            buy_in | part_year_1619,
            transitional_months(person, period) + months,
            MONTHS_IN_YEAR,
        )
