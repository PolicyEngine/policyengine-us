from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.hhs_smi import smi as annual_smi
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg as annual_fpg
from policyengine_us.variables.gov.states.wv.dhhr.ccap.wv_ccap_countable_income import (
    EARNED_SOURCES,
    counts_only_profit,
    has_excluded_earnings,
)
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)


class wv_ccap_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Currently enrolled in West Virginia CCAP under the over-income exception"
    definition_period = MONTH
    defined_for = StateCode.WV
    reference = "https://bfa.wv.gov/media/6766/download?inline"
    documentation = (
        "Answer yes only for a current recipient continuing care after income "
        "rose above intake under Manual §4.7.1. A new application or a blank "
        "answer uses the intake limits."
    )


def _entered(spm_unit, name, period):
    # Core fills omitted units with zero when a neighbor supplies a total.
    if not has_input_for_period(spm_unit.simulation, name, period):
        return np.zeros(spm_unit.count, dtype=bool)
    rows = own_entries(spm_unit, name, [period])
    if rows is None:
        # A direct array input covers the entire population.
        return np.ones(spm_unit.count, dtype=bool)
    return np.array([value is not None for (value,) in rows])


def _guidelines(spm_unit, period, parameters, p, continuation_applies):
    smi = spm_unit("wv_ccap_smi", period)
    fpg = spm_unit("wv_ccap_fpg", period)
    if not continuation_applies:
        return smi, fpg

    # Only restore the dated values when a partial input displaced them.
    smi_given = _entered(spm_unit, "wv_ccap_smi", period)
    fpg_given = _entered(spm_unit, "wv_ccap_fpg", period)
    if np.any(smi_given) and not np.all(smi_given):
        size = spm_unit("wv_ccap_family_size", period)
        state = spm_unit.household("state_code_str", period.this_year)
        program_year = period.start.year - (period.start.month < 10)
        table_year = program_year - int(p.smi_year_lag)
        dated = annual_smi(size, state, f"{table_year}-10-01", parameters)
        smi = where(smi_given, smi, (dated / MONTHS_IN_YEAR).astype(smi.dtype))
    if np.any(fpg_given) and not np.all(fpg_given):
        size = spm_unit("wv_ccap_family_size", period)
        group = spm_unit.household("state_group_str", period.this_year)
        dated = annual_fpg(size, group, period, parameters, year_lag=p.fpg_year_lag)
        fpg = where(fpg_given, fpg, (dated / MONTHS_IN_YEAR).astype(fpg.dtype))
    return smi, fpg


def _annual_income_cents(spm_unit, period, sources):
    name = "wv_ccap_countable_income"
    entered = _entered(spm_unit, name, period)
    if np.any(entered):
        monthly = spm_unit(name, period).astype(np.float64)
        reported = np.rint(monthly * 100) * MONTHS_IN_YEAR
        if np.all(entered):
            return reported

    person = spm_unit.members
    year = period.this_year
    # Use the same family and earnings as the monthly fee calculation.
    member = person("wv_ccap_family_member", period)
    excluded = has_excluded_earnings(person, year)
    cents = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        # SSI is the only monthly source. Avoid dividing annual dollars by
        # twelve and rounding each month's share before the comparison.
        monthly_source = source == "ssi"
        amount = person(source, period if monthly_source else year)
        if counts_only_profit(source, period):
            amount = max_(amount, 0)
        source_cents = np.rint(amount.astype(np.float64) * 100)
        if source in EARNED_SOURCES:
            source_cents = where(excluded, 0, source_cents)
        cents += source_cents * MONTHS_IN_YEAR if monthly_source else source_cents
    calculated = spm_unit.sum(where(member, cents, 0))
    if np.any(entered):
        return where(entered, reported, calculated)
    return calculated


class wv_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for West Virginia CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.WV
    reference = (
        "https://bfa.wv.gov/media/6766/download?inline#page=25",
        # PDF pages 1 and 5-6
        "https://bfa.wv.gov/media/6826/download?inline#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.ccap.income
        # Appendix A's October 2024 schedule and Manual §4.7.1.
        continuation_applies = str(period.start) >= "2024-10-01"
        smi, fpg = _guidelines(spm_unit, period, parameters, p, continuation_applies)

        # Appendix A caps intake at 185% of the guideline, and each scale stops at
        # 85% of the state median income, which binds from ten people ($9,247 a
        # month). Appendix A prints each limit to the nearest dollar. Round to
        # cents first so floating-point noise can't move a tie.
        fpl_limit = np.floor(np.round(fpg * p.fpl_limit, 2) + 0.5)
        smi_limit = np.floor(np.round(smi * p.smi_limit, 2) + 0.5)
        intake = min_(fpl_limit, smi_limit)
        if not continuation_applies:
            income_eligible = spm_unit("wv_ccap_countable_income", period) <= intake
        else:
            enrolled = spm_unit("wv_ccap_enrolled", period)
            limit = where(enrolled, smi_limit, intake).astype(np.float64)
            income = _annual_income_cents(spm_unit, period, p.countable_income.sources)
            income_eligible = income <= limit * MONTHS_IN_YEAR * 100
        # As before, is_tanf_enrolled does not distinguish child-only TANF
        # cases that must pass the income test under Manual §3.2.1.4.
        is_tanf = spm_unit("is_tanf_enrolled", period)
        return is_tanf | income_eligible
