from policyengine_us.model_api import *


class medicaid_part_year_coverage_fraction(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = "/1"
    label = "Share of the year covered by Medicaid routes that apply month by month"
    documentation = (
        "Reported family Medicaid months and the months of each route tested "
        "by month, up to twelve. A year with fewer than twelve gives no yearly "
        "Medicaid category. Medicaid then pays for these months, and the "
        "Marketplace credit and CHIP cover the other months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-2-B",
        "https://uscode.house.gov/us/usc/t42/s1396r-6/",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
    )

    def formula_2015(person, period, parameters):
        family = person("medicaid_transitional_coverage_fraction", period)
        months = np.rint(family * MONTHS_IN_YEAR)
        months = months + person("tn_ecf_choices_worker_eligible_months", period)
        return min_(months, MONTHS_IN_YEAR) / MONTHS_IN_YEAR
