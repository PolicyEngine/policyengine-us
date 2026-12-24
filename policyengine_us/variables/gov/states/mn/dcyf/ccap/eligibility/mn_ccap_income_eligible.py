from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.mn.dcyf.ccap.eligibility.mn_ccap_at_redetermination import (
    certification_history,
)


class mn_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota CCAP based on income"
    documentation = (
        "Apply the published October 12, 2026 income limits for the full "
        "October 2026 model month. For family sizes outside the published "
        "table, use the state median income for the model month."
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        # Minn. Stat. 142E.10, subd. 1 — financial eligibility (formerly
        # 119B.09); DHS-6413N and DHS-6413O income limits.
        "https://www.revisor.mn.gov/statutes/cite/142E.10",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413N-ENG#page=5",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413O-ENG#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.income
        annual_smi = spm_unit("hhs_smi", period.this_year)
        limit = annual_smi * p.smi_rate[_income_limit_type(spm_unit, period)]
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        return countable_income <= limit

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.income
        size = spm_unit("spm_unit_size", period.this_year)
        limit_type = _income_limit_type(spm_unit, period)
        published_limit = p.published_limit[clip(size, 2, 13)][limit_type]

        # The published schedule covers sizes 2 through 13.
        state = spm_unit.household("state_code_str", period.this_year)
        calculated_limit = smi(size, state, period, parameters) * p.smi_rate[limit_type]
        limit = where((size >= 2) & (size <= 13), published_limit, calculated_limit)
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        return countable_income <= limit


def _income_limit_type(spm_unit, period):
    enrolled = spm_unit("mn_ccap_enrolled", period)
    _, renewing = certification_history(spm_unit, period)
    # Section 142E.10 subd. 1 uses the same 67% limit at renewal
    # and at entry for MFIP and DWP families.
    on_mfip_or_dwp = spm_unit("is_tanf_enrolled", period)
    return select(
        [enrolled & ~renewing, renewing | on_mfip_or_dwp],
        ["exit_during_period", "entrance_mfip"],
        default="entrance_other",
    )
