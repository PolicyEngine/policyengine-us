from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.aca_fpg import (
    CONTIGUOUS_STATE_GROUP,
    STATE_GROUPS_WITHOUT_GUIDELINE,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def last_year_guideline_and_ratio(spm_unit, period, parameters):
    """Return last year's school meal poverty guideline for this year's
    household, and its income as a share of that guideline.

    USDA's income limits run from July 1 through June 30 (42 U.S.C.
    1758(b)(1)(A)), so schools use last year's guideline through June.
    """
    state_group = spm_unit.household("state_group_str", period)
    in_territory = np.isin(state_group, STATE_GROUPS_WITHOUT_GUIDELINE)
    guideline = fpg(
        spm_unit("spm_unit_size", period),
        where(in_territory, CONTIGUOUS_STATE_GROUP, state_group),
        period,
        parameters,
        year_lag=1,
    )
    # The stored total is a sum of whole cents, held at 32 bits.
    income = spm_unit("school_meal_countable_income", period).astype(np.float64)
    ratio = np.round(income, 2) / guideline
    # Drop the digits past the tenth decimal, which hold the noise of the
    # division, so that an income exactly at a state's percentage limit passes.
    return guideline, np.floor(ratio * 1e10) / 1e10


class school_meal_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "School meal federal poverty guideline"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Poverty guideline behind the school meal income eligibility "
        "guidelines. USDA applies the guideline for the 48 contiguous states "
        "and the District of Columbia to Guam and the territories, for which "
        "HHS defines no guideline; Alaska and Hawaii keep their own."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1758/#b-1-A",
        "https://www.govinfo.gov/content/pkg/FR-2026-04-09/pdf/2026-06842.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        guideline = spm_unit("spm_unit_fpg", period)
        state_group = spm_unit.household("state_group_str", period)
        in_territory = np.isin(state_group, STATE_GROUPS_WITHOUT_GUIDELINE)
        size = spm_unit("spm_unit_size", period)
        contiguous_guideline = fpg(size, CONTIGUOUS_STATE_GROUP, period, parameters)
        return where(in_territory, contiguous_guideline, guideline)
