from policyengine_us.model_api import *


class medicaid_cost(Variable):
    value_type = float
    entity = Person
    label = "Medicaid_cost"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t42/s1396a/"
    defined_for = "medicaid_enrolled_for_any_month"

    def formula(person, period, parameters):
        share = where(
            person("medicaid_part_year_family_coverage", period),
            person("medicaid_transitional_coverage_fraction", period),
            1,
        )
        if period.start.year in (2015, 2016):
            state = person.household("state_code_str", period)
            categories = parameters(period).gov.hhs.medicaid.eligibility.categories
            category = person("medicaid_category", period)
            expansion = (
                (category == category.possible_values.ADULT)
                & np.isin(state, ["AK", "LA"])
                & (categories.adult.income_limit[state] == -np.inf)
            )
            if expansion.any():
                # Other routes can cover the months before expansion. Reported
                # family months have no dates, so retain their existing treatment
                # when the overlap with expansion cannot be determined.
                # medicaid_category names ADULT only after every mandatory group,
                # so just these optional groups are left.
                alternative = (
                    (person("medicaid_transitional_coverage_fraction", period) > 0)
                    | person("is_transitional_for_medicaid", period)
                    | person("is_young_adult_for_medicaid", period)
                    | person("is_optional_senior_or_disabled_for_medicaid", period)
                    | person("is_medically_needy_for_medicaid", period)
                    # The line above is false beside expansion unless entered.
                    | person("meets_medicaid_medically_needy_limits", period)
                    | person("is_working_disabled_buy_in_for_medicaid", period)
                    | person("is_medicaid_1115_mec_adult", period)
                )
                months = 0
                for month in period.get_subperiods(MONTH):
                    p = parameters(month).gov.hhs.medicaid.eligibility.categories
                    months = months + (p.adult.income_limit[state] > -np.inf)
                share = where(expansion & ~alternative, months / MONTHS_IN_YEAR, share)
        return person("medicaid_cost_if_enrolled", period) * share
