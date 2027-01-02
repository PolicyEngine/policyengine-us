from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.ok.dhs.tanf.income.ok_tanf_dependent_care_deduction import (
    pay_eligible_for_care,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_is_assistance_unit_member import (
    _before_birth,
    _receives_ssi,
)
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_left_out_by_age_or_status import (
    _dependent_at_home,
)


def _outside_income(spm_unit, period, parameters, ssi_dependent_exempts, members_pay):
    p = parameters(period).gov.states.ok.dhs.tanf.income
    person = spm_unit.members
    member = person("ok_tanf_is_assistance_unit_member", period)
    outside = person("ok_tanf_adult_outside_case", period) & ~member
    ssi = _receives_ssi(person, period)
    year = period.this_year
    dependent = person("is_tax_unit_dependent", year)
    age_limit = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
    adult = (person("age", year) >= age_limit.non_student) & ~dependent
    # OAC 340:10-3-26(2): an SSI or SSP recipient may receive support
    # for a member. If a child is excluded, the payee alone is ambiguous.
    support_received = max_(person("child_support_received", period), 0)
    excluded = ~member & ~_before_birth(person, period)
    excluded_child = excluded & ~adult & ~outside
    excluded_adult = ~member & adult & (ssi | (person("ok_ssp", period) > 0))
    support_payee = outside | (excluded_adult & ~person.spm_unit.any(excluded_child))

    # OAC 340:10-3-57(e), numbered (e)(1)(A) to (E) before September 2025.
    # Without marital units, spouse inference can miss separate returns.
    separate_return_spouse = (
        adult
        & person.family("is_married", year)
        & (person.family.sum(~dependent) == 2)
        & person.family.any(adult & member)
        & ~person.tax_unit.any(adult & member)
        & ~person.family.any(adult & person("is_separated", year))
    )
    # The model counts no income of a spouse on SSI, with or without the entry.
    spouse = outside & ~ssi & (person.marital_unit.any(member) | separate_return_spouse)
    if ssi_dependent_exempts:
        spouse = spouse & ~person.tax_unit.any(dependent & ssi)
    # OAC 340:10-3-57(h)(2), (f)(2) before September 2025: the income of a
    # parent left out for immigration status counts like a stepparent's.
    # Nobody enters who the parents are, so this takes every such person who
    # isn't somebody's dependent for a parent.
    noncitizen = (
        person("ok_tanf_left_out_by_age_or_status", period)
        & ~person("is_citizen_or_legal_immigrant", period.this_year)
        & ~_dependent_at_home(person, period.this_year)
    )
    # (1): OAC 340:10-3-33(1)(C) sets the lower work expense for a person
    # outside the case, whatever the hours. Half of the rest counts.
    earned = person("ok_tanf_gross_earned_income_person", period)
    after_work_expense = max_(earned - p.deductions.work_expense.calc(0), 0)
    net_earned = after_work_expense * (1 - p.disregard.rate)
    # Care costs come off that pay too. Take what the members' own pay leaves
    # of the deduction for the children in the case.
    unused_care = spm_unit.project(
        max_(
            spm_unit("ok_tanf_dependent_care_deduction", period)
            - pay_eligible_for_care(spm_unit, period, members_pay),
            0,
        )
    )
    noncitizen_pay = noncitizen * net_earned
    total_pay = person.spm_unit.sum(noncitizen_pay)
    share_of_pay = np.divide(
        noncitizen_pay,
        total_pay,
        out=np.zeros_like(total_pay),
        where=total_pay > 0,
    )
    net_earned = max_(net_earned - unused_care * share_of_pay, 0)
    # (2): unearned income counts in full.
    unearned = person("tanf_gross_unearned_income", period) - support_received
    # (3): the needs of the spouse and of dependents outside the case.
    needs = p.need_standard.calc(1 + person.tax_unit.sum(dependent & excluded))
    # (4): support paid to people outside the home.
    support_paid = add(person, period, ["child_support_expense", "alimony_expense"])
    share = max_(net_earned + unearned - needs - max_(support_paid, 0), 0)
    return spm_unit.sum(
        (support_payee | noncitizen) * support_received + (spouse | noncitizen) * share
    )


def outside_income_beside(spm_unit, period, parameters, members_pay):
    """What counts from adults outside the case beside this countable pay.

    The temporary disregard asks what would count without it, before the
    members' countable pay (ok_tanf_countable_earned_income) is known.
    """
    name = "ok_tanf_income_from_outside_case"
    supplied = has_input_for_period(spm_unit.simulation, name, period)
    if supplied:
        entered = spm_unit(name, period)
        missing = np.signbit(entered)
        if not missing.any():
            return entered
    if (period.start.year, period.start.month) < (2015, 10):
        return entered if supplied else spm_unit.filled_array(0.0)
    # The same date as in the variable's two formulas.
    before_revision = (period.start.year, period.start.month) < (2025, 10)
    calculated = _outside_income(
        spm_unit, period, parameters, before_revision, members_pay
    )
    return where(missing, calculated, entered) if supplied else calculated


class ok_tanf_income_from_outside_case(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF income from adults outside the assistance unit"
    unit = USD
    definition_period = MONTH
    # In a supplied array, distinguish an omitted unit from an entered zero.
    default_value = -0.0
    documentation = (
        "What counts when ok_tanf_adult_outside_case takes an adult out of "
        "the case: child support that the adult receives, and part of the "
        "income of a stepparent or of another member's spouse. The spouse is "
        "the other person in the member's marital unit or, on separate returns, "
        "one of exactly two nondependents in a family entered as married. "
        "Both must be adults and neither separated. Support received by an adult excluded "
        "by SSI or the state supplement also counts unless a child at home "
        "is outside the case. The model doesn't "
        "deduct the care costs of the spouse's own dependents. From July 2023 "
        "the same part of the income of an adult without qualifying "
        "immigration status counts, unless the adult is somebody's dependent."
    )
    reference = (
        # OAC 340:10-3-26(2), printed page 1439
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
        # Final rule effective September 15, 2025, printed page 1443
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=565",
        # The rule before that revision
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-57",
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-33",
    )
    defined_for = StateCode.OK

    def formula_2015_10_01(spm_unit, period, parameters):
        # Until September 14, 2025, no income of a spouse counted if the
        # spouse's dependent got SSI.
        members_pay = spm_unit("ok_tanf_countable_earned_income", period)
        return _outside_income(spm_unit, period, parameters, True, members_pay)

    def formula_2025_10_01(spm_unit, period, parameters):
        # The September 2025 revision strikes that sentence. This is the first
        # full month after it.
        members_pay = spm_unit("ok_tanf_countable_earned_income", period)
        return _outside_income(spm_unit, period, parameters, False, members_pay)
