from policyengine_us.model_api import *


def _cents(values):
    # Recover cents only if storing them reproduces the supplied amount.
    scaled = values.astype(np.float64) * 100
    cents = np.rint(scaled)
    whole = (cents / 100).astype(values.dtype) == values
    # A monthly input may be one twelfth of a whole-cent annual amount.
    scale = 100 * MONTHS_IN_YEAR
    annual = np.rint(values.astype(np.float64) * scale)
    matches = (annual / scale).astype(values.dtype) == values
    return where(whole, cents, where(matches, annual / MONTHS_IN_YEAR, scaled))


def _whole_cents(values):
    # A sum of float32 components can differ from the stored image of a cent.
    return np.rint(values.astype(np.float64) * 100)


def _annual_unearned_cents(spm_unit, period, parameters):
    # Keep twelfths of a cent until the monthly grant has been calculated.
    person = spm_unit.members
    support = spm_unit.sum(
        _whole_cents(person("child_support_received", period.this_year))
    )
    if has_input_for_period(spm_unit.simulation, "tanf_gross_unearned_income", period):
        gross = spm_unit.sum(
            _cents(person("tanf_gross_unearned_income", period)) * MONTHS_IN_YEAR
        )
    else:
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        gross = np.zeros_like(support)
        for source in sources:
            if source == "child_support_received":
                gross += support
            else:
                gross += spm_unit.sum(_whole_cents(person(source, period.this_year)))
    # 33 V.S.A. § 1103(f) disregards child support. Rule 2250.1(d) limits
    # the disregard to support actually received.
    p = parameters(period).gov.states.vt.dcf.reach_up.income.deductions
    return max_(gross - min_(support, p.child_support * 100 * MONTHS_IN_YEAR), 0)


class vt_reach_up_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Vermont Reach Up countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://law.justia.com/codes/vermont/title-33/chapter-11/section-1103/",
        "https://www.law.cornell.edu/regulations/vermont/13-220-Code-Vt-R-13-170-220-X",
    )
    defined_for = StateCode.VT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.reach_up.income.deductions
        gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        # 33 V.S.A. § 1103(f) disregards child support. Rule 2250.1(d) limits
        # the disregard to support actually received.
        child_support = add(spm_unit, period, ["child_support_received"])
        child_support_disregard = min_(child_support, p.child_support)
        return max_(gross_unearned - child_support_disregard, 0)

    def formula_2019_06_01(spm_unit, period, parameters):
        return _annual_unearned_cents(spm_unit, period, parameters) / (
            100 * MONTHS_IN_YEAR
        )
