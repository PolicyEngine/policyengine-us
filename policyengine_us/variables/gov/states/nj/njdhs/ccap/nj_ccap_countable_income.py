from policyengine_us.model_api import *


class nj_ccap_countable_income(Variable):
    value_type = float
    # Sparse monthly input arrays need a missing value distinct from an
    # entered zero. Signed zero preserves the numeric default for readers.
    default_value = -0.0
    entity = SPMUnit
    label = "New Jersey CCAP countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.NJ
    reference = "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY25-27.pdf#page=23"

    def formula(spm_unit, period, parameters):
        return annual_income_cents(spm_unit, period, parameters) / (
            100 * MONTHS_IN_YEAR
        )


def cents(amount):
    # Recover cents per person and source before any addition or proration.
    # From $131,072, several whole cents can share one 32-bit number. Take the
    # lowest, so that a family at a limit never counts as above it.
    value = amount.astype(np.float64)
    # Go half way to the next number below. At a power of two such as $262,144,
    # it is nearer than the next number above.
    stored = amount.astype(np.float32)
    below = np.nextafter(stored, np.float32(-np.inf)).astype(np.float64)
    lowest = np.ceil((stored.astype(np.float64) + below) / 2 * 100)
    # The cent has to convert back to the stored number. From $4,194,304, a cent
    # exactly half way can belong to the number below.
    converts_back = (lowest / 100).astype(np.float32) == stored
    lowest = where(converts_back, lowest, lowest + 1)
    return min_(np.rint(value * 100), lowest)


def entered_income_cents(monthly):
    # Recover the yearly cents behind a monthly amount that someone entered. An
    # amount entered for the year is stored in 32 bits before and after the
    # division by 12, so one month can stand for two yearly amounts a cent
    # apart. Take the lower one, as cents() does.
    nearest = np.rint(monthly.astype(np.float64) * MONTHS_IN_YEAR * 100)
    lower = (nearest - 1) / 100
    from_year = lower.astype(np.float32) / MONTHS_IN_YEAR
    from_month = (lower / MONTHS_IN_YEAR).astype(np.float32)
    shared = (from_year == monthly) | (from_month == monthly)
    return where(shared, nearest - 1, nearest)


def annual_income_cents(spm_unit, period, parameters):
    p = parameters(period).gov.states.nj.njdhs.ccap.income.countable_income
    # N.J.A.C. 10:15 does not enumerate an explicit minor-child earnings
    # exclusion the way VA (8VAC20-790-40(H)) and CT (17b-749-05(b)(2)(E))
    # do, and the PolicyEngine model cannot cite an on-point NJ rule.
    # Apply the same conservative minor-earnings filter Virginia uses
    # (`age >= 18`) to the earned-income sources. This matches VA's
    # explicit exclusion and is strictly narrower than counting all
    # household earnings; it is also consistent with the NJ CC-1
    # application form (03/24) Section D, which does not collect
    # minor children's earnings. Unearned income still counts for
    # all SPM-unit members.
    person = spm_unit.members
    # `age` is YEAR-defined; use period.this_year inside this
    # monthly formula to get the annual value instead of age/12.
    is_adult = person("age", period.this_year) >= 18
    annual = np.zeros(person.count, dtype=np.float64)
    for source in p.earned_sources:
        annual += cents(person(source, period.this_year)) * is_adult
    for source in p.unearned_sources:
        if spm_unit.entity.get_variable(source).definition_period == YEAR:
            annual += cents(person(source, period.this_year))
        else:
            monthly = person(source, period).astype(np.float64)
            annual += cents(monthly * MONTHS_IN_YEAR)
    return spm_unit.sum(annual)
