from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    annual_assessment,
    reported_amount,
)


class md_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland Child Care Scholarship (CCS) income eligible"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-21.pdf#page=2",
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.03",
        # PDF pages 4, 20-21
        "https://mgaleg.maryland.gov/meeting_material/2026/w&m%20-%20134146885147130127%20-%20Briefing%20materials.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.msde.ccs.income
        year = period.this_year
        size = spm_unit("spm_unit_size", year)
        state = spm_unit.household("state_code_str", year)
        smi_period = f"{p.smi_frozen_year}-10-01" if p.smi_freeze_in_effect else year
        annual_smi = smi(size, state, smi_period, parameters)
        if not p.smi_freeze_in_effect and has_input_for_period(
            spm_unit.simulation, "hhs_smi", year
        ):
            median, supplied = reported_amount(spm_unit, "hhs_smi", year)
            annual_smi = where(supplied, median, annual_smi)
        enrolled = spm_unit("md_ccs_enrolled", period)
        rate = where(enrolled, p.smi_rate.continuation, p.smi_rate.initial)
        annual_income = annual_assessment(spm_unit, period, parameters)
        # Compare annual ten-thousandths of a dollar. Both percentage factors
        # retain their full precision without binary noise at equality.
        return np.rint(annual_income * 10_000) <= np.rint(annual_smi * rate * 10_000)
