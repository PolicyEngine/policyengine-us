from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_is_outside_family import (
    outside_family,
)


def decimal_values(values):
    # Core stores dollars and rates as float32. Use their shortest round-trip
    # decimal representation before arithmetic (e.g. 0.65, not 0.649999976).
    # Unlike cent rounding, this preserves fractional monthly amounts.
    if values.dtype == np.float32:
        return values.astype(str).astype(np.float64)
    return values.astype(np.float64)


def family_size(spm_unit, period):
    outside = outside_family(spm_unit.members, period) | spm_unit.members(
        "wa_wccc_custodian_not_counted", period
    )
    return spm_unit("spm_unit_size", period.this_year) - spm_unit.sum(outside)


def annual_smi_limit(spm_unit, period, parameters, rate):
    year = period.start.year - (period.start.month < 10)
    size = family_size(spm_unit, period)
    state = spm_unit.household("state_code_str", period.this_year)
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
        # This keeps the stored rate. wa_wccc_income_limit_comparison works out
        # the yearly limit to the cent.
        rate = spm_unit("wa_wccc_smi_rate", period)
        annual_limit = annual_smi_limit(spm_unit, period, parameters, rate)
        return annual_limit / MONTHS_IN_YEAR
