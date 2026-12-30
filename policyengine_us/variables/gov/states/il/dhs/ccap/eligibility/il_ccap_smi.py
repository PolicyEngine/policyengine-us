from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_military_retirement_pay import (
    family_size,
)
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def il_ccap_annual_smi(spm_unit, period, parameters):
    """The yearly state median income in the July schedule, in 64-bit."""
    year = period.start.year - (period.start.month < 7)
    july_first = f"{year}-07-01"
    size = family_size(spm_unit, period)
    state = spm_unit.household("state_code_str", period.this_year)
    return smi(size, state, july_first, parameters)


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
        return il_ccap_annual_smi(spm_unit, period, parameters) / MONTHS_IN_YEAR
