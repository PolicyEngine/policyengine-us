from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class sc_ccap_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Carolina CCAP based on income"
    documentation = (
        "From October 2025, the income test uses the SMI for the eligibility "
        "month and an inclusive whole-dollar annual limit."
    )
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=89",
        "https://scchildcare.org/media/pskhwthx/income-guidelines-2025-2026.pdf#page=1",
        "https://scchildcare.org/media/4ajlv0j0/october2026policymanual.pdf#page=114",
        "https://www.scchildcare.org/media/cr5dc51w/submitted-version-of-the-ccdf-ffy-2025-2027-for-south-carolina-as-of-7-1-24pdf.pdf#page=17",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        countable_income = spm_unit("sc_ccap_countable_income", period)
        monthly_smi = spm_unit("hhs_smi", period)
        return countable_income <= monthly_smi * p.entrance_rate

    def formula_2025_10_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sc.dss.ccap.income
        enrolled = spm_unit("sc_ccap_enrolled", period)
        rate = where(enrolled, p.exit_rate, p.entrance_rate)
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, period, parameters)
        annual_limit = np.floor(annual_smi * rate + 0.5)
        monthly_income = spm_unit("sc_ccap_countable_income", period)
        annual_income = np.round(monthly_income.astype(float) * MONTHS_IN_YEAR, 2)
        return annual_income <= annual_limit
