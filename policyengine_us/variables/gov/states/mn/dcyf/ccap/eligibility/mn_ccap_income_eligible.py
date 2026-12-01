from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class mn_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota CCAP based on income"
    documentation = (
        "Beginning in October 2026, use the state median income for the "
        "model month. Apply the October 12, 2026 update for the full "
        "October 2026 model month."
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
        annual_smi = spm_unit("hhs_smi", period.this_year)
        return _income_eligible(spm_unit, period, parameters, annual_smi)

    def formula_2026_10_01(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        # Use the SMI at the start of the month. The October 12, 2026
        # income limits and copays apply for the full October model month.
        annual_smi = smi(size, state, period, parameters)
        return _income_eligible(spm_unit, period, parameters, annual_smi)


def _income_eligible(spm_unit, period, parameters, annual_smi):
    # Apply the 85% during-period limit to enrolled families.
    p = parameters(period).gov.states.mn.dcyf.ccap.income.smi_rate
    enrolled = spm_unit("mn_ccap_enrolled", period)
    # Minnesota Family Investment Program / Diversionary Work Program
    # families enter at 67% of SMI; all other families enter at 47%.
    on_mfip_or_dwp = spm_unit("is_tanf_enrolled", period)
    entrance_rate = where(
        on_mfip_or_dwp,
        p.entrance_mfip,
        p.entrance_other,
    )
    smi_rate = where(enrolled, p.exit_during_period, entrance_rate)
    countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
    return countable_income <= annual_smi * smi_rate
