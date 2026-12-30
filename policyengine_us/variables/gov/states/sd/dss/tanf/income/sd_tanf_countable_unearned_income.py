from policyengine_us.model_api import *


def unearned_income_without_support(person, period):
    # Gross unearned income includes child support, which South Dakota excludes
    # unless it is passed through to the assistance unit.
    return person("tanf_gross_unearned_income", period) - person(
        "child_support_received", period
    )


def yearly_cents(amount):
    """Twelve times a monthly amount, in whole cents.

    This recovers the cents that float32 loses, whether somebody entered the
    month or the engine divided a yearly entry by twelve.
    """
    return np.rint(amount.astype(np.float64) * MONTHS_IN_YEAR * 100)


def exempt_interest(person, period):
    # Interest from sources other than a trust doesn't count.
    interest = person("interest_income", period.this_year).astype(np.float64)
    cap = max_(np.rint(interest * 100), 0)
    kept = np.clip(yearly_cents(person("sd_tanf_non_trust_interest", period)), 0, cap)
    # Interest income is spread evenly over the year. Allocate only the
    # excess over each monthly cap, in proportion to unused capacity.
    excess = np.zeros_like(cap)
    room = np.zeros_like(cap)
    for month in period.this_year.get_subperiods(MONTH):
        entry = max_(yearly_cents(person("sd_tanf_non_trust_interest", month)), 0)
        excess += max_(entry - cap, 0)
        room += max_(cap - entry, 0)
    share = np.divide(excess, room, out=np.zeros_like(cap), where=room > 0)
    return (kept + (cap - kept) * min_(share, 1)) / (MONTHS_IN_YEAR * 100)


def income_of_members_and_parents(spm_unit, period, income):
    person = spm_unit.members
    member = person("sd_tanf_is_assistance_unit_member", period)
    parent = person("sd_tanf_parent_of_dependent_child", period)
    child = person("sd_tanf_dependent_child", period)
    count_all = spm_unit(
        "sd_tanf_uses_earlier_rules", period.this_year
    ) | ~spm_unit.any(child)
    return where(
        count_all,
        spm_unit.sum(income),
        spm_unit.sum(where(member | parent, income, 0)),
    )


class sd_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:10:03:04",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A06.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/7076.pdf#page=1",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        income = unearned_income_without_support(spm_unit.members, period)
        return income_of_members_and_parents(spm_unit, period, income)

    def formula_2009_12_21(spm_unit, period, parameters):
        person = spm_unit.members
        income = unearned_income_without_support(person, period)
        income = income - exempt_interest(person, period)
        # Enter support on the child or someone in the same SPM unit.
        # Only that unit counts the payment.
        support_received = person("sd_tanf_child_support_received", period)
        return income_of_members_and_parents(spm_unit, period, income) + spm_unit.sum(
            max_(support_received, 0)
        )
