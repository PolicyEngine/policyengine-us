from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class md_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland Child Care Scholarship (CCS) income eligible"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-21.pdf#page=2",
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.03",
        "https://mgaleg.maryland.gov/2022RS/Chapters_noln/CH_525_hb0995E.pdf#page=2",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.msde.ccs.income
        countable_income = spm_unit("md_ccs_countable_income", period)
        year = period.this_year
        size = spm_unit("spm_unit_size", year)
        state = spm_unit.household("state_code_str", year)
        smi_period = f"{p.smi_frozen_year}-10-01" if p.smi_freeze_in_effect else year
        annual_smi = smi(size, state, smi_period, parameters)
        enrolled = spm_unit("md_ccs_enrolled", period)
        rate = where(enrolled, p.smi_rate.continuation, p.smi_rate.initial)
        annual_limit = annual_smi * rate

        # Match the storage precision and monthly conversion of annual income.
        monthly_limit = annual_limit.astype(countable_income.dtype) / MONTHS_IN_YEAR
        return countable_income <= monthly_limit
