from policyengine_us.model_api import *


class medicaid_part_year_buy_in_fraction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of the year barred from the Marketplace credit by part-year Medicaid"
    documentation = (
        "Months of a working disabled Buy-In or section 1619 status plus family "
        "Medicaid months, as a share of the year, when they leave at least "
        "one month for the Marketplace. Zero for everyone else, including a "
        "person whose Marketplace coverage got advance payments."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-2-B",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-2#c_2",
    )

    def formula_2015(person, period, parameters):
        category = person("medicaid_category", period)
        months = person("medicaid_coverage_months_if_enrolled", period)
        categories = category.possible_values
        part_year = (
            (
                (category == categories.WORKING_DISABLED_BUY_IN)
                | (category == categories.SSI_RECIPIENT)
            )
            & (months < MONTHS_IN_YEAR)
            & person("is_medicaid_eligible", period)
            & ~person("aca_advance_ptc_paid_on_eligible_estimate", period)
        )
        return where(part_year, months / MONTHS_IN_YEAR, 0)
