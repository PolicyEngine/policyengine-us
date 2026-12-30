from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.transitional.medicaid_transitional_coverage_fraction import (
    transitional_months,
)


class medicaid_part_year_buy_in_fraction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of the year barred from the Marketplace credit by a partial Buy-In"
    documentation = (
        "Months eligible for a working disabled Buy-In plus reported family "
        "Medicaid months, as a share of the year, when they leave at least "
        "one month for the Marketplace. Eligibility alone bars the premium "
        "tax credit for a month, so a month the worker declines counts too. "
        "Zero for everyone else, including a person whose Marketplace "
        "coverage got advance payments."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-2-B",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-2#c_2",
    )

    def formula_2015(person, period, parameters):
        category = person("medicaid_category", period)
        buy_in = (
            (category == category.possible_values.WORKING_DISABLED_BUY_IN)
            & person("is_medicaid_eligible", period)
            & ~person("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
        if not buy_in.any():
            return 0
        # ADD counts the months. A plain yearly read returns December alone.
        months = transitional_months(person, period) + person(
            "is_working_disabled_buy_in_for_medicaid_monthly", period, options=[ADD]
        )
        return where(buy_in & (months < MONTHS_IN_YEAR), months / MONTHS_IN_YEAR, 0)
