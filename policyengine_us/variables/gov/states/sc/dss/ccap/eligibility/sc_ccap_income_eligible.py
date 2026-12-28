from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class sc_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Carolina CCAP based on income"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=114",
        "https://scchildcare.org/media/l3mj1s4l/income-guidelines-effective-october12026.pdf#page=1",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=37",
        "https://www.scchildcare.org/media/cr5dc51w/submitted-version-of-the-ccdf-ffy-2025-2027-for-south-carolina-as-of-7-1-24pdf.pdf#page=17",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        countable_income = spm_unit("sc_ccap_countable_income", period)
        size = spm_unit("spm_unit_size", period)
        state = spm_unit.household("state_code_str", period)
        # The state median income changes each October, so read the month's.
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        return countable_income <= monthly_smi * p.smi_rate

    def formula_2026_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, period, parameters)

        # Keep the existing family test for child welfare cases. Homelessness
        # alone waives the fee but does not waive the entrance limit.
        person = spm_unit.members
        child_welfare = spm_unit.any(
            person("is_in_foster_care", period)
            | person("receives_or_needs_protective_services", period.this_year)
        )
        enters = spm_unit("sc_ccap_is_new_applicant", period) & ~child_welfare
        rate = where(enters, p.entrance_rate, p.smi_rate)
        # DSS publishes whole-dollar annual limits.
        annual_limit = np.floor(annual_smi * rate + 0.5)
        countable_income = spm_unit("sc_ccap_countable_income", period)
        return countable_income <= annual_limit.astype(np.float32) / MONTHS_IN_YEAR
