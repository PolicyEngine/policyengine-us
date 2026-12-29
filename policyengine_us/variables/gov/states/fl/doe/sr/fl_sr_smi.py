from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.doe.sr.eligibility.fl_sr_child_only_unit import (
    child_only_members,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class fl_sr_smi(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida School Readiness monthly state median income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.elclc.org/wp-content/uploads/2025/10/2025-2026-Sliding-Fee-Schedule-for-10012025-4-and-6-Percent.pdf#page=2",
        "https://www.elchc.org/wp-content/uploads/2026/06/ELCHC-2026-2027-Sliding-Fee-FY-2027.pdf#page=1",
        "https://flrules.elaws.us/fac/6m-4.200",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Keep the precision of the size-adjusted SMI for the eligibility limit.
        self.dtype = np.dtype(np.float64)

    def formula(spm_unit, period, parameters):
        # Each sliding fee schedule uses the state median income estimates of one
        # federal fiscal year. The schedule effective October 1, 2025 uses fiscal
        # year 2026. The 2026-27 schedule, effective July 1, 2026, uses fiscal year
        # 2027, three months before that year starts. Later years keep the July 1
        # start, the first day of Florida's fiscal year.
        year = period.start.year
        month = period.start.month
        first_month = 7 if year >= 2026 else 10
        if month >= first_month:
            instant_str = f"{year}-10-01"
        else:
            instant_str = f"{year - 1}-10-01"
        size = spm_unit("spm_unit_size", period.this_year)
        _, count = child_only_members(spm_unit, period, parameters)
        size = where(count > 0, count, size)
        state = spm_unit.household("state_code_str", period.this_year)
        annual_smi = smi(size, state, instant_str, parameters)
        return annual_smi / MONTHS_IN_YEAR
