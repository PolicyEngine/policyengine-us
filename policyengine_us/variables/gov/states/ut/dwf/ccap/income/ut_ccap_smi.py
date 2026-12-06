from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class ut_ccap_smi(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "Utah CCAP monthly state median income"
    unit = USD
    defined_for = StateCode.UT
    reference = (
        "https://jobs.utah.gov/occ/provider/table1025.pdf#page=9",
        "https://jobs.utah.gov/occ/provider/table1026.pdf#page=8",
        # PDF pages 3, 6 in both HHS notices
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_IM2025-02_SMIStateTable_Att4.pdf#page=3",
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_Att4SMITable_States_FY2027.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.copay
        size = spm_unit("spm_unit_size", period.this_year)
        capped_size = min_(size, p.max_household_size)
        state = spm_unit.household("state_code_str", period.this_year)
        return smi(capped_size, state, period, parameters) / MONTHS_IN_YEAR
