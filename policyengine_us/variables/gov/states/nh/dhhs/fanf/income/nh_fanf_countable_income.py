from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period

# A yearly amount in cents is a whole number of these shares of a dollar a month.
SHARES_PER_DOLLAR = 100 * MONTHS_IN_YEAR

# A person's profits and losses from these sources count together.
SELF_EMPLOYMENT_SOURCES = (
    "self_employment_income_before_lsr",
    "sstb_self_employment_income_before_lsr",
)


def stored_cents(amounts):
    # Amounts are stored in 32 bits. Below $131,072 that is off by less than
    # half a cent. So for an amount in whole cents, the nearest cent is the true
    # one. An amount with fractions of a cent can land on the next cent.
    return np.round(amounts.astype(np.float64) * 100)


def entered_amount(amounts, shares_per_dollar=(SHARES_PER_DOLLAR, 100)):
    # The cent that storage turns into this monthly amount or, for an entry for
    # the year, the twelfth of a cent. An amount with neither keeps its value.
    wide = amounts.astype(np.float64)
    entered = wide
    for shares in shares_per_dollar:
        nearest = np.round(wide * shares) / shares
        entered = where(nearest.astype(amounts.dtype) == amounts, nearest, entered)
    return entered


def is_left_out(population, period, name):
    # An entry for one family fills the whole run. Everyone without an entry
    # gets the default, -0.0, which differs from an entered zero.
    amounts = population(name, period)
    has_entry = has_input_for_period(population.simulation, name, period)
    return has_entry & (amounts == 0) & np.signbit(amounts)


def is_entered(population, period, name):
    # Whether each member's own entry gives the amount for the month.
    has_entry = has_input_for_period(population.simulation, name, period)
    return has_entry & ~is_left_out(population, period, name)


def earlier_rules_amount(amounts):
    # A family that keeps the earlier rules (nh_fanf_uses_earlier_rules) keeps
    # the stored monthly amount, at the cent where one fits.
    return entered_amount(amounts, shares_per_dollar=(100,))


def fanf_gross_income(person, period, parameters, name, earlier_rules=None):
    # Add up whole cents of each source's stored amount and divide by twelve
    # last, so that storage error can't move a family across the strict income
    # limit or the grant floor.
    # He-W 654.01(b)-(c) and 654.02(a): a loss counts as zero and isn't
    # subtracted from other income. The rules don't say whether two businesses
    # of one person offset each other. Here they do, because He-W 601.04(n)
    # defines self-employment earnings as one amount for the individual.
    p = parameters(period).gov.hhs.tanf.cash.income.sources
    sources = p.earned if name == "tanf_gross_earned_income" else p.unearned
    cents = business_cents = np.zeros(person.count)
    calculated = size = parts = np.zeros(person.count)
    for source in sources:
        if person.entity.get_variable(source).definition_period == MONTH:
            amounts, months = person(source, period), 1
        else:
            amounts, months = person(source, period.this_year), MONTHS_IN_YEAR
        source_cents = stored_cents(amounts) * (MONTHS_IN_YEAR / months)
        if source in SELF_EMPLOYMENT_SOURCES:
            business_cents = business_cents + source_cents
        else:
            cents = cents + max_(source_cents, 0)
        monthly = amounts.astype(np.float64) / months
        calculated = calculated + monthly
        size = size + np.abs(monthly)
        parts = parts + (monthly != 0)
    own_total = (cents + max_(business_cents, 0)) / SHARES_PER_DOLLAR
    total = person(name, period)
    left_out = is_left_out(person, period, name)
    if has_input_for_period(person.simulation, name, period):
        # An entered total keeps its value, however close it is to the sources.
        counts_sources = left_out
    else:
        # Nobody entered a total for this month, but a reform can change how it
        # is calculated. Storage moves the sum of the sources by at most one
        # 32-bit step for each source: half a step for the source's monthly
        # amount and half a step for adding it. A total further away keeps its
        # own value.
        storage_error = parts * np.spacing(size.astype(np.float32))
        counts_sources = np.abs(total - calculated) <= storage_error
    # By the earlier rules, a loss lowers the total.
    signed_total = where(left_out, calculated.astype(total.dtype), total)
    if earlier_rules is None:
        earlier_rules = person.spm_unit("nh_fanf_uses_earlier_rules", period)
    return where(
        earlier_rules,
        earlier_rules_amount(signed_total),
        where(counts_sources, own_total, entered_amount(total)),
    )


def fanf_income_sum(spm_unit, period, parameters, name):
    return spm_unit.sum(fanf_gross_income(spm_unit.members, period, parameters, name))


def fanf_total_income(spm_unit, period, parameters, earned):
    unearned = fanf_income_sum(
        spm_unit, period, parameters, "tanf_gross_unearned_income"
    )
    # Remove double-precision residue from the disregard and deductions
    # well below the precision of the float32 monthly sources. Supplied
    # countable totals bypass this calculation and retain their full value.
    return np.round(earned + unearned, 10)


def fanf_countable_income(spm_unit, period, parameters, name, earned_name):
    # A family without an entry keeps its own income when another family in the
    # run enters countable income.
    income = spm_unit(name, period)
    left_out = is_left_out(spm_unit, period, name)
    if not left_out.any():
        return income
    earned = spm_unit(earned_name, period)
    own_income = fanf_total_income(spm_unit, period, parameters, earned)
    return where(left_out, own_income, income)


class nh_fanf_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Hampshire FANF countable income"
    unit = USD
    definition_period = MONTH
    # Keep omitted entries numerically zero but distinct from an entered zero.
    default_value = -0.0
    reference = (
        "https://www.dhhs.nh.gov/sr_htm/html/sr_97-03_dated_02_97.htm",
        "https://www.dhhs.nh.gov/fam_htm/newfam.htm",
    )
    defined_for = StateCode.NH

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve fractions through the strict income test and grant floor.
        self.dtype = np.float64

    def formula(spm_unit, period, parameters):
        earned = spm_unit("nh_fanf_countable_earned_income", period)
        return fanf_total_income(spm_unit, period, parameters, earned)
