from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ok.dhs.tanf.eligibility.ok_tanf_is_assistance_unit_member import (
    _receives_ssi,
)


def _outside_income(spm_unit, period, parameters, ssi_dependent_exempts):
    p = parameters(period).gov.states.ok.dhs.tanf.income
    person = spm_unit.members
    member = person("ok_tanf_is_assistance_unit_member", period)
    outside = person("ok_tanf_adult_outside_case", period) & ~member
    ssi = _receives_ssi(person, period)
    # OAC 340:10-3-57(e), numbered (e)(1)(A) to (E) before September 2025.
    dependent = person("is_tax_unit_dependent", period.this_year)
    # The model counts no income of a spouse on SSI, with or without the entry.
    spouse = outside & ~ssi & person.marital_unit.any(member)
    if ssi_dependent_exempts:
        spouse = spouse & ~person.tax_unit.any(dependent & ssi)
    # (1): OAC 340:10-3-33(1)(C) sets the lower work expense for a person
    # outside the case, whatever the hours. Half of the rest counts.
    earned = person("ok_tanf_gross_earned_income_person", period)
    after_work_expense = max_(earned - p.deductions.work_expense.calc(0), 0)
    net_earned = after_work_expense * (1 - p.disregard.rate)
    # (2): unearned income counts in full.
    unearned = person("tanf_gross_unearned_income", period)
    # (3): the needs of the spouse and of dependents outside the case.
    needs = p.need_standard.calc(1 + person.tax_unit.sum(dependent & ~member))
    # (4): support paid to people outside the home.
    support_paid = add(person, period, ["child_support_expense", "alimony_expense"])
    share = max_(net_earned + unearned - needs - max_(support_paid, 0), 0)
    return spm_unit.sum(spouse * share)


class ok_tanf_income_from_outside_case(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF income from adults outside the assistance unit"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The part of a stepparent's income, or of the income of another "
        "member's spouse, that counts when ok_tanf_adult_outside_case takes "
        "the spouse out of the case. The spouse is the other person in the "
        "member's marital unit. The model doesn't deduct the care costs of "
        "the spouse's own dependents."
    )
    reference = (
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
        return _outside_income(spm_unit, period, parameters, True)

    def formula_2025_10_01(spm_unit, period, parameters):
        # The September 2025 revision strikes that sentence. This is the first
        # full month after it.
        return _outside_income(spm_unit, period, parameters, False)
