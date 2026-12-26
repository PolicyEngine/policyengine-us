from policyengine_us.model_api import *


class is_fl_sr_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Income-eligible for the Florida School Readiness program"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/laws/statutes/2025/1002.81",
        "https://www.elclc.org/wp-content/uploads/2025/10/2025-2026-Sliding-Fee-Schedule-for-10012025-4-and-6-Percent.pdf#page=2",
        "https://flrules.elaws.us/fac/6m-4.200",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.doe.sr.eligibility.income
        countable_income = spm_unit("fl_sr_countable_income", period)
        monthly_smi = spm_unit("fl_sr_smi", period)
        enrolled = spm_unit("fl_sr_enrolled", period)
        # New applicants enter at 55% SMI; enrolled families remain eligible
        # through 85% SMI at redetermination.
        rate = where(enrolled, p.exit_smi_rate, p.entry_smi_rate)
        income_limit = monthly_smi * rate
        # A supplied monthly amount has never passed through annual
        # float32 storage. Allow only the last bit of SMI arithmetic.
        if has_input_for_period(spm_unit.simulation, "fl_sr_countable_income", period):
            return countable_income <= np.nextafter(income_limit, np.inf)

        # Annual sources are stored as float32. Compare at that precision
        # once, after combining all people and sources.
        annual_income = (countable_income * MONTHS_IN_YEAR).astype(np.float32)
        annual_limit = (income_limit * MONTHS_IN_YEAR).astype(np.float32)
        return annual_income <= annual_limit
