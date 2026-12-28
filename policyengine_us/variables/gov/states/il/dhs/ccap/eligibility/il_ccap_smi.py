from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


class il_ccap_smi(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Illinois CCAP monthly state median income"
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=173299",
        "https://www.dhs.state.il.us/page.aspx?item=178315",
    )

    def formula(spm_unit, period, parameters):
        year = period.start.year - (period.start.month < 7)
        july_first = f"{year}-07-01"
        size = spm_unit("spm_unit_size", period.this_year)
        state = spm_unit.household("state_code_str", period.this_year)
        return smi(size, state, july_first, parameters) / MONTHS_IN_YEAR
