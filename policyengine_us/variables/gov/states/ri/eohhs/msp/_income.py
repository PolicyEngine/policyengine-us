from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_spouse_income import (
    msp_countable_amounts,
    msp_spouses_combine_income,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def ri_msp_income_test(person, period, parameters, tier, federal_result):
    p = parameters(period).gov.states.ri.eohhs.msp.income_limit
    rate = p[tier]
    if not rate:
        return federal_result
    income = person("msp_countable_income", period)
    spouse = _ssi_spouse_index(person, period.this_year)
    joint = msp_spouses_combine_income(person, period, spouse)
    tests_as_couple = person("msp_tests_as_couple", period)
    deemed = ~joint & tests_as_couple
    undeemed_income = income
    if np.any(deemed):
        personal, _, _ = msp_countable_amounts(person, period, parameters, spouse)
        undeemed_income = where(deemed, personal / MONTHS_IN_YEAR, income)
    # QMB and SLMB count a joint applicant couple, but do not deem a
    # nonapplying spouse's income. QI also counts deemed income.
    own_fpg = fpg(1 + joint, "CONTIGUOUS_US", period, parameters) / MONTHS_IN_YEAR
    slmb_subsumed = p.slmb == p.qmb
    if tier == "qi":
        deemed_fpg = (
            fpg(1 + tests_as_couple, "CONTIGUOUS_US", period, parameters)
            / MONTHS_IN_YEAR
        )
        if not slmb_subsumed:
            return (undeemed_income < own_fpg * p.slmb) | (income < deemed_fpg * rate)
        return (undeemed_income <= np.ceil(own_fpg * p.slmb)) | (
            income <= np.ceil(deemed_fpg * rate)
        )
    if tier == "slmb" and not slmb_subsumed:
        return undeemed_income < own_fpg * rate
    return undeemed_income <= np.ceil(own_fpg * rate)
