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
        waiver = person("tn_ecf_choices_worker_eligible_months", period)
        if not (waiver > 0).any():
            return family
        # A partial award normally has no annual enrollment. Only an
        # explicit decision on the waiver can override the service record.
        sim = person.simulation
        if has_input_for_period(
            sim, "medicaid_category", period
        ) and has_input_for_period(sim, "medicaid_enrolled", period):
            category = person("medicaid_category", period)
            declined = (
                category == category.possible_values.TN_ECF_CHOICES_WORKING_DISABLED
            ) & ~person("medicaid_enrolled", period)
            waiver = where(declined, 0, waiver)
        # Exclude an overlapping or uncovered service month only once.
        # Read only supplied decisions here. Calculated monthly coverage
        # already depends on this fraction through the annual category.
        for month in period.get_subperiods(MONTH):
            omit = month.start.month <= months
            if has_input_for_period(
                sim, "medicaid_covered_in_month_if_enrolled", month
            ):
                omit |= ~person("medicaid_covered_in_month_if_enrolled", month)
            elif has_input_for_period(sim, "medicaid_category_monthly", month):
                current = person("medicaid_category_monthly", month)
                omit |= current == current.possible_values.NONE
            omit &= waiver > 0
            if omit.any():
                waiver = waiver - (
                    omit & person("tn_ecf_choices_worker_eligible", month)
                )
        return min_(months + waiver, MONTHS_IN_YEAR) / MONTHS_IN_YEAR
