from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi as monthly_smi


class mn_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Minnesota CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        # Minn. Stat. 142E.10, subd. 1 — financial eligibility (formerly
        # 119B.09); DHS-6413N entrance and exit limits.
        "https://www.revisor.mn.gov/statutes/cite/142E.10",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413N-ENG#page=6",
        "https://edocs.dhs.state.mn.us/lfserver/Public/DHS-6413O-ENG#page=5",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.mn.dcyf.ccap.income.smi_rate
        countable_income = spm_unit("mn_ccap_countable_income", period.this_year)
        smi = spm_unit("hhs_smi", period.this_year)
        enrolled = spm_unit("mn_ccap_enrolled", period)
        # Minnesota Family Investment Program / Diversionary Work Program
        # families enter at 67% of SMI; all other families enter at 47%.
        on_mfip_or_dwp = spm_unit("is_tanf_enrolled", period)
        entrance_rate = where(
            on_mfip_or_dwp,
            p.entrance_mfip,
            p.entrance_other,
        )
        # Section 142E.10 subd. 1 uses the MFIP entry percentage at
        # redetermination. DHS-6413N publishes whole-dollar limits.
        renewing = enrolled & spm_unit("mn_ccap_at_redetermination", period)
        # Use the SMI in force in the renewal month. Schedules N and O
        # round size-adjusted SMI and then the percentage to whole dollars.
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        current_smi = monthly_smi(size, state, period, parameters)
        rounded_smi = np.floor(current_smi + 0.5)
        renewal_limit = np.floor(rounded_smi * p.entrance_mfip + 0.5)
        ordinary_limit = smi * where(enrolled, p.exit_during_period, entrance_rate)
        return countable_income <= where(renewing, renewal_limit, ordinary_limit)
