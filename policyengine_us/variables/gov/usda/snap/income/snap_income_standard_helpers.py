from policyengine_us.model_api import *

# 7 CFR 273.9(a)(1)(i), (a)(2)(i):
# https://www.govinfo.gov/content/pkg/CFR-2025-title7-vol4/pdf/CFR-2025-title7-vol4-sec273-9.pdf#page=1
SNAP_CONTIGUOUS_US_GUIDELINE_AREAS = ["GU", "VI"]

# The rules count whole cents, so a smaller difference is none.
HALF_A_CENT = 0.005


def exceeds_snap_limit(amount, limit, ignored_excess=0):
    """Whether a monthly amount is over a limit.

    7 USC 2014(c) bars income that "exceeds" the limit. Adding each person's
    yearly amount divided by 12 can come out a fraction of a cent above a limit
    that the household only meets, so an excess under half a cent counts as
    none. Where a state disregards a larger excess, an excess below
    `ignored_excess` counts as none too, and one equal to it doesn't.
    """
    excess = np.asarray(amount, dtype=np.float64) - np.asarray(limit, dtype=np.float64)
    return excess >= max_(ignored_excess - HALF_A_CENT, HALF_A_CENT)


def exceeds_snap_gross_limit(spm_unit, period, parameters, income, limit):
    """Whether gross income is over a gross income limit, as the state tests it."""
    p = parameters(period).gov.usda.snap.income.rounding.gross_limit_excess
    state = spm_unit.household("state_code_str", period)
    ignored_excess = np.isin(state, p.states) * p.ineligible_amount
    return exceeds_snap_limit(income, limit, ignored_excess)


def _snap_fpg_context(spm_unit, period):
    """Return SNAP's guideline area and October reference date."""
    state_group = spm_unit.household("state_group_str", period.this_year)
    state_group = np.where(
        np.isin(state_group, SNAP_CONTIGUOUS_US_GUIDELINE_AREAS),
        "CONTIGUOUS_US",
        state_group,
    )
    year = period.start.year
    month = period.start.month
    if month >= 10:
        instant_str = f"{year}-10-01"
    else:
        instant_str = f"{year - 1}-10-01"
    return state_group, instant_str


def snap_monthly_fpg_amounts(spm_unit, period, parameters):
    """Monthly poverty guideline for the first person and for each additional
    person, from the guidelines SNAP adopts each October 1 (7 CFR 273.9(a)(3)).

    Guam and the Virgin Islands use the guidelines for the 48 contiguous
    States and the District of Columbia (7 CFR 273.9(a)(1)(i) and (a)(2)(i)),
    so they read the contiguous-US guideline rather than their own zero
    placeholders. This mapping is specific to SNAP income standards; the
    households keep their own state group elsewhere.
    """
    state_group, instant_str = _snap_fpg_context(spm_unit, period)
    p_fpg = parameters(instant_str).gov.hhs.fpg
    first_person = p_fpg.first_person[state_group] / MONTHS_IN_YEAR
    additional_person = p_fpg.additional_person[state_group] / MONTHS_IN_YEAR
    return first_person, additional_person


def snap_monthly_income_standard(spm_unit, period, parameters, rate):
    """Monthly SNAP income standard at `rate` times the poverty guideline.

    Per 7 CFR 273.9(a)(3)(i)-(ii) and (a)(4), the monthly standard is rounded
    up to the next whole dollar. For households larger than the threshold
    size, the per-person increment is rounded up separately and added to the
    standard for the threshold size, so the standard can exceed rounding up
    the whole product.
    """
    p = parameters(period).gov.usda.snap.income.limit
    fpg = spm_unit("snap_fpg", period)
    size = spm_unit("snap_unit_size", period)
    _, increment = snap_monthly_fpg_amounts(spm_unit, period, parameters)
    additional_people = max_(size - p.increment_household_size_threshold, 0)
    # Derive the threshold-size guideline from snap_fpg so that inputs
    # overriding snap_fpg still determine the standard.
    threshold_size_fpg = fpg - additional_people * increment
    # Round to cents before taking the ceiling so single-precision error in
    # snap_fpg cannot push an exact whole-dollar amount up an extra dollar.
    # Annual guidelines are $10 multiples, so at rates of 1.0 and 1.3 the
    # exact monthly amounts are multiples of $1/120 and never carry a
    # fraction in (0, 0.005) that cent rounding would drop. A rate with three
    # or more decimals, or a snap_fpg override with a sub-half-cent remainder,
    # could round the standard $1 low.
    standard = np.ceil(np.round(rate * threshold_size_fpg, 2))
    rounded_increment = np.ceil(np.round(rate * increment, 2))
    return standard + additional_people * rounded_increment
