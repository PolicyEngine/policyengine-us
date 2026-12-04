from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class va_ccsp_smi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Virginia CCSP monthly state median income"
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_Att4SMITable_States_FY2027.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        # The HHS SMI table in effect for this month starts in October.
        return smi(size, state, period, parameters) / MONTHS_IN_YEAR
