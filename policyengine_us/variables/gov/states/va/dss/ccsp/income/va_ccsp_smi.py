from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def annual_smi_for_month(spm_unit, period, parameters):
    """Use the annual HHS table in effect in the benefit month."""
    size = spm_unit("va_ccsp_family_size", period.this_year)
    state = spm_unit.household("state_code_str", period.this_year)
    return smi(size, state, period, parameters)


class va_ccsp_smi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Virginia CCSP monthly state median income"
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-96/subpart-H/section-96.85#p-96.85(b)",
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_Att4SMITable_States_FY2027.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        return annual_smi_for_month(spm_unit, period, parameters) / MONTHS_IN_YEAR
