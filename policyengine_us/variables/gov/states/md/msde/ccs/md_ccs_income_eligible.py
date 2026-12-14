from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    annual_countable_income,
    income_amount,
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
        if not p.smi_freeze_in_effect and has_input_for_period(
            spm_unit.simulation, "hhs_smi", year
        ):
            annual_smi = income_amount(spm_unit, "hhs_smi", year)
        else:
            size = spm_unit("spm_unit_size", year)
            state = spm_unit.household("state_code_str", year)
            smi_period = (
                f"{p.smi_frozen_year}-10-01" if p.smi_freeze_in_effect else year
            )
            annual_smi = smi(size, state, smi_period, parameters)
        enrolled = spm_unit("md_ccs_enrolled", period)
        rate = where(enrolled, p.smi_rate.continuation, p.smi_rate.initial)
        # Both the household-size factor and the eligibility rate are whole
        # percentages. Four decimal places retain their full product in dollars
        # and remove binary arithmetic noise at equality.
        annual_limit = np.round(annual_smi * rate, 4)

        # Compare before monthly conversion, except for a reported monthly amount.
        if has_input_for_period(spm_unit.simulation, "md_ccs_countable_income", period):
            monthly = income_amount(spm_unit, "md_ccs_countable_income", period)
            return monthly <= annual_limit / MONTHS_IN_YEAR
        return annual_countable_income(spm_unit, period, parameters) <= annual_limit
