from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_in_kind_support_month import (
    SSIInKindSupportMonth,
    _counted_food,
    _parental_inside_counts,
    _support_periods,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_larger,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


class ssi_pmv_applies(Variable):
    value_type = bool
    entity = Person
    label = "SSI presumed maximum value rule applies"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1140",
        "https://www.ecfr.gov/current/title-20/section-416.1141",
        "https://www.ecfr.gov/current/title-20/section-416.1147#p-416.1147(c)",
        "https://www.ecfr.gov/current/title-20/section-416.1148#p-416.1148(b)(1)",
        "https://www.ecfr.gov/current/title-20/section-416.420",
        "https://www.govinfo.gov/content/pkg/FR-2024-03-27/pdf/2024-06464.pdf#page=1",
    )

    def formula(person, period, parameters):
        arrangement = person("ssi_federal_living_arrangement", period)
        is_own_household = arrangement == SSIFederalLivingArrangement.OWN_HOUSEHOLD
        # Under 416.1147(c), support entered for either spouse counts for
        # both when both are in their own household. The one-third reduction
        # excludes a spouse from the presumed value rule (416.1140(a)(1)).
        receives_support = ssi_own_support_counts(person, period, parameters)
        parental = (
            arrangement == SSIFederalLivingArrangement.CHILD_IN_PARENTAL_HOUSEHOLD
        )
        return (parental & receives_support) | (
            is_own_household & _ssi_couple_larger(person, period, receives_support)
        )


def ssi_own_support_counts(person, period, parameters):
    """Whether the presumed value rule covers help entered for the person.

    ssi_pmv_applies also counts the help entered for an eligible spouse.
    """
    arrangement = person("ssi_federal_living_arrangement", period)
    is_own_household = arrangement == SSIFederalLivingArrangement.OWN_HOUSEHOLD
    outside = person("ssi_receives_outside_shelter_support", period)
    inside = person("ssi_receives_shelter_from_others_in_household", period)
    # Under 20 CFR 416.420(a), SSA budgets the second prior income
    # month. food_counts dates that income month (89 FR 21199).
    # Food received only on or after September 30, 2024 is excluded;
    # otherwise SSA applies the monthly PMV without daily proration.
    income_period = period.offset(-2, "month")
    # Read this one parameter at each date. parameters(date) builds the
    # whole parameter tree for a date no other formula has asked for,
    # and the income month's last day is such a date every month.
    p_food_counts = parameters.gov.ssa.ssi.income.ism.food_counts
    food_counts = bool(p_food_counts(income_period.start))
    food_counts_at_month_end = bool(p_food_counts(income_period.stop))
    exclusion_starts_this_month = food_counts and not food_counts_at_month_end
    # Use the income month's food receipt when that month falls in
    # the payment year. One-year households lack prior-year inputs.
    support_period = (
        income_period if income_period.start.year == period.start.year else period
    )
    receives_food = person("ssi_receives_food_from_others", support_period)
    support_month = person("ssi_in_kind_support_month", period.this_year)
    second_month = support_month == SSIInKindSupportMonth.SECOND_MONTH_BEFORE
    receives_counted_food = receives_food & food_counts
    # Read the day-specific flag only in the transition month, so
    # earlier payments do not cache inputs before the model starts.
    if exclusion_starts_this_month:
        food_only_after_exclusion = person(
            "ssi_food_from_others_only_on_or_after_food_exclusion", income_period
        )
        receives_counted_food = receives_counted_food & ~food_only_after_exclusion
    payment_month = support_month == SSIInKindSupportMonth.PAYMENT_MONTH
    if np.any(payment_month):
        receives_counted_food = where(
            payment_month,
            _counted_food(person, period, p_food_counts),
            receives_counted_food,
        )
    if np.any(second_month):
        for month, selected in _support_periods(person, period, second_month):
            receives_counted_food = where(
                selected,
                _counted_food(person, month, p_food_counts),
                receives_counted_food,
            )
            outside = where(
                selected, person("ssi_receives_outside_shelter_support", month), outside
            )
            inside = where(
                selected,
                person("ssi_receives_shelter_from_others_in_household", month),
                inside,
            )
    # 416.1148(b)(1) counts shelter from any source other than the parent.
    # In C, use the away entry or a return without a parent to identify it.
    parental = arrangement == SSIFederalLivingArrangement.CHILD_IN_PARENTAL_HOUSEHOLD
    if not np.any(parental):
        return is_own_household & (outside | inside | receives_counted_food)
    inside_counts = _parental_inside_counts(person, period)
    if np.any(parental & second_month):
        for month, selected in _support_periods(person, period, second_month):
            inside_counts = where(
                selected, _parental_inside_counts(person, month), inside_counts
            )
    return (
        parental & (outside | (inside_counts & (inside | receives_counted_food)))
    ) | (is_own_household & (outside | inside | receives_counted_food))
