from policyengine_us.model_api import *


def unearned_income_without_support(person, period, gross_unearned):
    # Gross unearned income includes child support, which South Dakota excludes
    # unless it is passed through to the assistance unit.
    return gross_unearned - person("child_support_received", period)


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


def countable_unearned_income(spm_unit, period, gross_unearned):
    person = spm_unit.members
    cap = max_(add(person, period, ["interest_income"]), 0)
    kept = np.clip(person("sd_tanf_non_trust_interest", period), 0, cap)
    # Interest income is spread evenly over the year. Allocate only the
    # excess over each monthly cap, in proportion to unused capacity.
    excess = np.zeros_like(cap)
    room = np.zeros_like(cap)
    for month in period.this_year.get_subperiods(MONTH):
        entry = max_(person("sd_tanf_non_trust_interest", month), 0)
        excess += max_(entry - cap, 0)
        room += max_(cap - entry, 0)
    share = np.divide(excess, room, out=np.zeros_like(cap), where=room > 0)
    exempt_interest = kept + (cap - kept) * min_(share, 1)
    income = unearned_income_without_support(person, period, gross_unearned)
    income = income - exempt_interest
    # Enter support on the child or someone in the same SPM unit.
    # Only that unit counts the payment.
    support_received = person("sd_tanf_child_support_received", period)
    return income_of_members_and_parents(spm_unit, period, income) + spm_unit.sum(
        max_(support_received, 0)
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
        person = spm_unit.members
        gross_unearned = person("tanf_gross_unearned_income", period)
        income = unearned_income_without_support(person, period, gross_unearned)
        return income_of_members_and_parents(spm_unit, period, income)

    def formula_2009_12_21(spm_unit, period, parameters):
        gross_unearned = spm_unit.members("tanf_gross_unearned_income", period)
        return countable_unearned_income(spm_unit, period, gross_unearned)
