from fractions import Fraction

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_claim_wages import claim_wages


def _cent_range(amount):
    """Lowest and highest whole cents that float32 stores as this amount,
    or the nearest cent when it stores no whole cent as it.

    PolicyEngine Core stores every float variable as float32. For a whole-cent
    amount entered directly, the range holds exactly that amount below
    $131,072. Above $131,072 float32 cannot always tell adjacent cents apart:
    it stores both $150,000.23 and $150,000.24 as $150,000.234375, and the
    range holds both. The model rounds the stored value to the nearest cent
    only when float32 stores no whole cent as that value (an amount that is
    not a whole cent, such as imputed microdata, below $131,072); otherwise
    it uses the compatible whole-cent range.
    """
    stored = np.asarray(amount, dtype=np.float32)
    below = np.nextafter(stored, np.float32(-np.inf)).astype(np.float64)
    above = np.nextafter(stored, np.float32(np.inf)).astype(np.float64)
    exact = stored.astype(np.float64)
    # The amounts float32 stores as this value lie between the midpoints to
    # its neighbors, whose spacing halves just below a power of two. Both
    # sums and products are exact in float64.
    low = np.ceil((exact + below) * 50)
    high = np.floor((exact + above) * 50)
    # A midpoint cent belongs to this value only if float32 rounds it here.
    low = np.where((low / 100).astype(np.float32) != stored, low + 1, low)
    high = np.where((high / 100).astype(np.float32) != stored, high - 1, high)
    # When float32 stores no whole cent as this value (an amount between two
    # cents, such as $31,000.004), read it as its nearest cent.
    between = low > high
    nearest = np.round(exact * 100)
    low = np.where(between, nearest, low)
    high = np.where(between, nearest, high)
    return low.astype(np.int64), high.astype(np.int64)


def _at_least(left, left_factor, right, right_factor):
    """left * left_factor >= right * right_factor in exact integers, using
    Python integers where an int64 factor or product could overflow."""
    largest = max(
        abs(left_factor),
        abs(right_factor),
        int(np.abs(left).max(initial=0)) * abs(left_factor),
        int(np.abs(right).max(initial=0)) * abs(right_factor),
    )
    if largest < 2**62:
        return left * left_factor >= right * right_factor
    return (
        left.astype(object) * left_factor >= right.astype(object) * right_factor
    ).astype(bool)


class nv_ui_monetarily_eligible(Variable):
    documentation = """
    Nevada UI monetary eligibility under NRS 612.375(1). Under paragraph (d),
    within the base period the person has been paid wages (1) equal to or
    exceeding 1 1/2 times the high quarter wages, or (2) in each of at least
    three of the four base period quarters. A claimant paid benefits in an
    earlier benefit year must also meet the closing text's test of pay earned
    since that year began (nv_ui_meets_requalifying_test). Failing only that
    test bars payment; it does not mean that the claimant has no new benefit
    year or weekly benefit amount under the statute (see nv_ui).

    The high quarter is the base period quarter "in which the person's total
    wages were highest", so a person with base period wages has positive high
    quarter wages no greater than base period wages. Inputs that break this
    (high quarter wages of zero, or above base period wages) are treated as
    incomplete and fail both routes. NRS 612.375 sets no high quarter dollar
    minimum, so claimants with valid high quarter wages below $400 who pass
    either route, and the later-year test if it applies, receive a $16 weekly
    benefit amount under NRS 612.340(1).

    Wages are compared in whole cents. Enter each wage total directly in
    dollars and cents: a total summed in float32 before it is entered can be
    a cent off, which the model cannot detect. The model rounds a stored
    value to the nearest cent only when float32 stores no whole cent as that
    value; otherwise it uses the compatible whole-cent range. Above
    $131,072, float32 storage cannot always tell adjacent cents apart, so
    each wage stands for the range of cents float32 stores as its value, and
    the test passes when a compatible pair of cent amounts meets the 1 1/2
    times line. A claimant slightly short of the line can therefore pass:
    by up to two cents with base-period wages below $262,144, and by more
    where float32 spacing widens at higher wages.

    The model computes this only for people in Nevada households. A claim
    filed from another state against Nevada wages (an interstate claim with
    Nevada as the liable state) is not modeled.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Nevada Unemployment Insurance"
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = (
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec030",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec340",
        "https://www.leg.state.nv.us/NRS/NRS-612.html#NRS612Sec375",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.detr.unemployment_insurance.eligibility
        high_quarter_wages = claim_wages(person)("nv_ui_high_quarter_wages", period)
        base_period_wages = claim_wages(person)("nv_ui_base_period_wages", period)
        quarters_with_wages = person("nv_ui_quarters_with_wages", period)
        # "has within his or her base period been paid wages from employers";
        # the highest quarter is positive and part of the base period total.
        # Compare whole cents as an exact integer cross-product: a float32
        # product can miss the line by a fraction of a cent ($15,000.06
        # against 1.5 x $10,000.04). Each wage is the range of cents float32
        # cannot tell apart (see _cent_range); a record fails a test only when
        # no cents within those ranges pass it.
        base_low, base_high = _cent_range(base_period_wages)
        high_low, high_high = _cent_range(high_quarter_wages)
        has_valid_wages = (high_high > 0) & (high_low <= base_high)
        multiple = Fraction(str(float(p.bpw_to_hqw_multiple)))
        meets_multiple_test = _at_least(
            base_high, multiple.denominator, high_low, multiple.numerator
        )
        meets_quarters_test = quarters_with_wages >= p.quarters_with_wages
        return (
            has_valid_wages
            & (meets_multiple_test | meets_quarters_test)
            & person("nv_ui_meets_requalifying_test", period)
        )
