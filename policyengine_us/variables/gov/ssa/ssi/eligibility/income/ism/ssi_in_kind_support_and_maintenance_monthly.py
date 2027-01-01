from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_in_kind_support_month import (
    SSIInKindSupportMonth,
    _support_periods,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_larger,
)
from policyengine_us.model_api import *


class ssi_in_kind_support_and_maintenance_monthly(Variable):
    value_type = float
    entity = Person
    label = "SSI in-kind support and maintenance"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1130",
        "https://www.ecfr.gov/current/title-20/section-416.1140",
        "https://www.ecfr.gov/current/title-20/section-416.1147#p-416.1147(c)",
    )

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "ssi_in_kind_support_and_maintenance")
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        # Own-household recipients count shelter support as unearned income.
        # Under 416.420(a), ssi_pmv_applies dates support to the income month.
        # The PMV rule caps ISM at the presumed maximum value.
        # If the recipient provides an actual shelter value (rebuttal),
        # ISM is the lesser of the actual value and the PMV.
        # Another person's household: VTR FBR adjustment, not here.
        # Child in parental household: deeming replaces ISM.
        # Medical treatment facility: ISM not countable ($30 rate).
        pmv_applies = person("ssi_pmv_applies", period)
        pmv_amount = person("ssi_pmv_amount_monthly", period)
        # Only share amounts covered by the presumed value rule (416.1140(a)(1),
        # 416.1147(c)). By convention each entry represents the whole amount,
        # so use the larger entry when the spouses report different values.
        actual = ssi_own_shelter_support_value(person, period)
        actual_value = _ssi_couple_larger(person, period, where(pmv_applies, actual, 0))
        has_actual = actual_value > 0
        ism_value = where(has_actual, min_(pmv_amount, actual_value), pmv_amount)
        return pmv_applies * ism_value


def ssi_own_shelter_support_value(person, period):
    """The shelter value entered for the person, without a spouse's entry."""
    actual = person("ssi_shelter_support_value", period)
    # The value comes from the month whose shelter ssi_pmv_applies counts.
    second_month = (
        person("ssi_in_kind_support_month", period.this_year)
        == SSIInKindSupportMonth.SECOND_MONTH_BEFORE
    )
    if np.any(second_month):
        for month, selected in _support_periods(person, period, second_month):
            actual = where(selected, person("ssi_shelter_support_value", month), actual)
    return actual
