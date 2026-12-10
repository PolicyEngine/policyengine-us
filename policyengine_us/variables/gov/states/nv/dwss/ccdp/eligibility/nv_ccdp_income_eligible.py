from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility._nv_ccdp_income import (
    nv_ccdp_income_limit,
    nv_ccdp_monthly_income,
    nv_ccdp_ordinary_annual_income,
)


class nv_ccdp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Nevada CCDP based on income"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/CC_PT_06-25_ANNUAL_INCOME_CHANGES_10.02.2025.pdf#page=1"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nv.dwss.ccdp.income
        # Countable income is YEAR-defined; convert to a monthly figure to
        # compare against the monthly SMI accessor.
        countable_income = (
            spm_unit("nv_ccdp_countable_income", period.this_year) / MONTHS_IN_YEAR
        )
        monthly_smi = spm_unit("nv_ccdp_smi", period)
        enrolled = spm_unit("nv_ccdp_enrolled", period)
        income_limit = monthly_smi * where(enrolled, p.smi_renewal, p.smi_intake)
        return countable_income <= income_limit

    def formula_2024_07_01(spm_unit, period, parameters):
        annual_income = nv_ccdp_ordinary_annual_income(spm_unit, period, parameters)
        monthly_smi = spm_unit("nv_ccdp_smi", period)
        limit = nv_ccdp_income_limit(spm_unit, period, parameters, monthly_smi)
        return nv_ccdp_monthly_income(annual_income) <= limit
