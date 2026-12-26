from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi


def decimal_values(values):
    # Core stores dollars and rates as float32. Use their shortest round-trip
    # decimal representation before arithmetic (e.g. 0.65, not 0.649999976).
    # Unlike cent rounding, this preserves fractional monthly amounts.
    if values.dtype == np.float32:
        return values.astype(str).astype(np.float64)
    return values.astype(np.float64)


def annual_smi_limit(spm_unit, period, parameters):
    year = period.start.year - (period.start.month < 10)
    size = spm_unit("spm_unit_size", period.this_year)
    state = spm_unit.household("state_code_str", period.this_year)
    rate = decimal_values(spm_unit("wa_wccc_smi_rate", period))
    return smi(size, state, f"{year}-10-01", parameters) * rate


class wa_wccc_smi_limit(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington WCCC monthly income limit"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005"

    def formula(spm_unit, period, parameters):
        return annual_smi_limit(spm_unit, period, parameters) / MONTHS_IN_YEAR
