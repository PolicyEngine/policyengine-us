from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_family_income import (
    msp_total_for_children,
)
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
    # The eligibility group includes the spouse and dependent children under
    # 19 who are not receiving SSI, even when none of their income is deemed
    # (210-RICR-40-05-1 §§ 1.11.2(A)(2) and 1.11.5(A)).
    child = (person("age", period.this_year) < 19) & (person("ssi", period) == 0)
    size = 1 + (spouse >= 0) + msp_total_for_children(person, period, spouse, child)
    guideline = fpg(size, "CONTIGUOUS_US", period, parameters) / MONTHS_IN_YEAR
    slmb_subsumed = p.slmb == p.qmb
    if tier == "qi":
        if not slmb_subsumed:
            return (undeemed_income < guideline * p.slmb) | (income < guideline * rate)
        return (undeemed_income <= np.ceil(guideline * p.slmb)) | (
            income <= np.ceil(guideline * rate)
        )
    if tier == "slmb" and not slmb_subsumed:
        return undeemed_income < guideline * rate
    return undeemed_income <= np.ceil(guideline * rate)
