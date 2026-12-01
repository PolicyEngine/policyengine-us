from policyengine_us.model_api import *


def _ongoing_income_limit(spm_unit, period, parameters):
    p = parameters(period).gov.states.ut.dwf.ccap.income
    return np.round(spm_unit("ut_ccap_smi", period) * p.smi_rate)


class ut_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Utah CCAP income eligible"
    definition_period = MONTH
    defined_for = StateCode.UT
    reference = (
        "https://jobs.utah.gov/occ/provider/r986700.pdf#page=5",
        "https://jobs.utah.gov/occ/provider/table1025.pdf#page=1",
        # PDF pages 1-2, 9
        "https://jobs.utah.gov/occ/provider/table1026.pdf#page=1",
        "https://jobs.utah.gov/customereducation/services/childcare/occsubsidyfact.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.income
        countable_income = spm_unit("ut_ccap_countable_income", period)
        return countable_income <= spm_unit("hhs_smi", period) * p.smi_rate

    def formula_2025_10_01(spm_unit, period, parameters):
        countable_income = spm_unit("ut_ccap_countable_income", period)
        return countable_income <= _ongoing_income_limit(spm_unit, period, parameters)

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.income
        enrolled = spm_unit("ut_ccap_enrolled", period)
        at_redetermination = spm_unit("ut_ccap_at_redetermination", period)
        person = spm_unit.members
        # Disability of an eligible child proxies approval for special-needs care.
        special_needs = spm_unit.any(
            person("is_disabled", period.this_year)
            & person("ut_ccap_eligible_child", period)
        )
        use_ongoing_limit = special_needs | (enrolled & ~at_redetermination)
        countable_income = spm_unit("ut_ccap_countable_income", period)
        ongoing_eligible = countable_income <= _ongoing_income_limit(
            spm_unit, period, parameters
        )
        # Each income group includes income through its published upper bound.
        income_group = spm_unit("ut_ccap_income_group", period)
        group_limit = where(enrolled, p.exit_income_group, p.entry_income_group)
        return where(use_ongoing_limit, ongoing_eligible, income_group <= group_limit)
