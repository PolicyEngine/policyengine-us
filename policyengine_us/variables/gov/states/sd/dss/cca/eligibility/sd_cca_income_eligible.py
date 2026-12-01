from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class sd_cca_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota CCA income eligible"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:47:01:05",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=16",
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=52",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        countable_income = spm_unit("sd_cca_countable_income", period)
        enrolled = spm_unit("is_sd_cca_enrolled", period)
        # spm_unit_fpg and hhs_smi are annual dollar amounts, so reading them
        # with the bare monthly period auto-divides them to monthly values.
        monthly_fpg = spm_unit("spm_unit_fpg", period)
        monthly_smi = spm_unit("hhs_smi", period)
        smi_limit = monthly_smi * p.smi_limit
        # Initial applicants must be at or below the lesser of 209% of the
        # federal poverty level and 85% of the state median income. Continuing
        # recipients remain eligible up to 85% of the state median income under
        # the graduated phase-out.
        initial_limit = min_(monthly_fpg * p.fpl_limit, smi_limit)
        income_limit = where(enrolled, smi_limit, initial_limit)
        return countable_income <= income_limit

    def formula_2026_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.income
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi_limit = smi(size, state, period, parameters) * p.smi_limit
        annual_fpg = spm_unit("sd_cca_fpg", period).astype(np.float64)
        annual_initial_limit = min_(annual_fpg * p.fpl_limit, annual_smi_limit)
        enrolled = spm_unit("is_sd_cca_enrolled", period)
        annual_limit = where(enrolled, annual_smi_limit, annual_initial_limit)
        monthly_limit = annual_limit / MONTHS_IN_YEAR
        countable_income = spm_unit("sd_cca_countable_income", period).astype(
            np.float64
        )
        # Income at the ceiling qualifies. Compare both amounts in cents.
        return np.round(countable_income, 2) <= np.round(monthly_limit, 2)
