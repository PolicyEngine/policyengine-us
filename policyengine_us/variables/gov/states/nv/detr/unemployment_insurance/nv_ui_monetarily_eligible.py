from fractions import Fraction

from policyengine_us.model_api import *


def _cent_range(amount):
    """Lowest and highest whole cents that float32 stores as this amount.

    PolicyEngine Core stores every float variable as float32. Rounding a
    float32 wage to the cent recovers its exact cents below $131,072, but
    above that float32 cannot always tell adjacent cents apart: it stores both
    $150,000.23 and $150,000.24 as $150,000.234375. Below $131,072 the range
    holds one amount, the exact cents.
    """
    stored = np.asarray(amount, dtype=np.float32)
    cents = stored.astype(np.float64) * 100
    # A stored float32 lies within half its spacing of the amount entered.
    half_spacing = np.spacing(np.abs(stored)).astype(np.float64) * 50
    low = np.ceil(cents - half_spacing).astype(np.int64)
    high = np.floor(cents + half_spacing).astype(np.int64)
    return low, high


class nv_ui_monetarily_eligible(Variable):
    """Nevada UI monetary eligibility under NRS 612.375(1)(d): within the base
    period the person has been paid wages (1) equal to or exceeding 1 1/2
    times the high quarter wages, or (2) in each of at least three of the four
    base period quarters.

    The high quarter is the base period quarter "in which the person's total
    wages were highest", so a person with base period wages has positive high
    quarter wages no greater than base period wages. Inputs that break this
    (high quarter wages of zero, or above base period wages) are treated as
    incomplete and fail both routes. NRS 612.375 sets no high quarter dollar
    minimum, so claimants with valid high quarter wages below $400 who pass
    either monetary test receive a $16 weekly benefit amount under
    NRS 612.340(1).

    Wages are compared in whole cents. Above $131,072, where float32 storage
    cannot tell adjacent cents apart, each test takes the amounts that favor
    the claimant, so a claimant within a cent or two of the 1 1/2 times line
    at those wage levels can pass.

    The model computes this only for people in Nevada households. A claim
    filed from another state against Nevada wages (an interstate claim with
    Nevada as the liable state) is not modeled.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Nevada Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.eligibility
        high_quarter_wages = person("nv_ui_high_quarter_wages", period)
        base_period_wages = person("nv_ui_base_period_wages", period)
        quarters_with_wages = person("nv_ui_quarters_with_wages", period)
        # "has within his or her base period been paid wages from employers";
        # the highest quarter is positive and part of the base period total.
        # Candidate: us-nv:ui-high-quarter-minimum
        # Compare whole cents as an exact integer cross-product: a float32
        # product can miss the line by a fraction of a cent ($15,000.06
        # against 1.5 x $10,000.04). Each wage is the range of cents float32
        # cannot tell apart (see _cent_range); a record fails a test only when
        # no cents within those ranges pass it.
        base_low, base_high = _cent_range(base_period_wages)
        high_low, high_high = _cent_range(high_quarter_wages)
        has_valid_wages = (high_high > 0) & (high_low <= base_high)
        multiple = Fraction(str(float(p.bpw_to_hqw_multiple)))
        meets_multiple_test = (
            base_high * multiple.denominator >= multiple.numerator * high_low
        )
        meets_quarters_test = quarters_with_wages >= p.quarters_with_wages
        return has_valid_wages & (meets_multiple_test | meets_quarters_test)
