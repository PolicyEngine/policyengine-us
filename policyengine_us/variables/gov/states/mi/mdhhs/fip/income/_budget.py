from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tanf.cash.income._clear_case import (
    PARENT_AGE_GAP,
    income_is_in_case,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)

SELF_EMPLOYMENT_SOURCES = (
    "self_employment_income_before_lsr",
    "sstb_self_employment_income_before_lsr",
)


def drop_cents(amount):
    # BEM 520 drops cents only from the final result of the computations behind
    # a worksheet entry. A yearly amount in cents divided by 12 is a multiple of
    # 1/1200 of a dollar, so this margin corrects single-precision noise and
    # never lifts a real fraction to the next dollar.
    margin = 0.0004
    return np.floor(np.asarray(amount, dtype=np.float64) + margin)


def storage_error(amount):
    """How far a stored 32-bit amount of this size can be from the true one.

    Yearly amounts in cents give countable income that is a multiple of
    $0.000167, so $0.00008 can't hide a real difference. One step between
    neighboring 32-bit numbers is larger from $1,024 up.
    """
    return max_(np.spacing(np.abs(amount).astype(np.float32)), 0.00008)


def is_clear_member(person, year):
    """Count only minors, the head and the spouse. Others keep the earlier result.

    If the spouse could be a grown child, the whole home keeps the earlier result.
    """
    age = person("age", year)
    head = person("is_tax_unit_head", year)
    spouse = person("is_tax_unit_spouse", year)
    home = person.spm_unit
    head_age = home.max(where(head, age, 0))
    possible_child = spouse & (age <= head_age - PARENT_AGE_GAP)
    return ((age < 18) | head | spouse) & ~home.any(possible_child)


def farm_profit(person, period):
    """Monthly farm profit. BEM 502: "farming" is self-employment, an LLC isn't."""
    year = period.this_year
    profit = max_(person("farm_operations_income", year), 0).astype(np.float64)
    if np.any(profit > 0):
        # An entered total of the month's earnings already holds the profit.
        name = "tanf_gross_earned_income"
        entered = reported(person, name, period) & (person(name, period) > 0)
        counts = income_is_in_case(person, year) & is_clear_member(person, year)
        profit = where(counts & ~entered, profit, 0)
    return profit / MONTHS_IN_YEAR


def worksheet_earned_income(spm_unit, period, p, rate):
    """BEM 520 lines C1-C7 (20 percent) and D1-D7 (50 percent)."""
    person = spm_unit.members
    counts = person("mi_fip_is_in_financial_group", period) & ~person(
        "mi_fip_is_exempt_student_earner", period
    )
    sources = [
        person(source, period).astype(np.float64) for source in SELF_EMPLOYMENT_SOURCES
    ]
    gross = person("tanf_gross_earned_income", period).astype(np.float64)
    # Wages and self-employment are separate entries. A loss in one, or for one
    # person, does not offset the other.
    wages = max_(gross - sum(sources), 0) * counts
    self_employment = (
        sum(max_(source, 0) for source in sources) + farm_profit(person, period)
    ) * counts
    flat = min_(wages + self_employment, p.flat)
    remainder = max_(
        drop_cents(spm_unit.sum(wages))
        + drop_cents(spm_unit.sum(self_employment))
        - drop_cents(spm_unit.sum(flat)),
        0,
    )
    return remainder - drop_cents(remainder * rate)
