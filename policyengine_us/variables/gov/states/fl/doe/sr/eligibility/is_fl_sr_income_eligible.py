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
        # Fla. Stat. 1002.81(6): income may not exceed the limit. Countable
        # income adds whole cents in 64 bits, so income a cent above the limit
        # fails, unless one source is $131,072 or more: 32 bits can store two
        # neighbouring cents as one amount there, and the lower cent counts.
        # Rounding clears only the remainder of the division by 12.
        excess = (countable_income - income_limit) * MONTHS_IN_YEAR
        return np.round(excess, 6) <= 0
