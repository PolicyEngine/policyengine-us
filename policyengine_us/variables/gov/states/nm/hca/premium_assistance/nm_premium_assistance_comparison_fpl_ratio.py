from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.hca.premium_assistance.nm_premium_assistance_fpl_ratio import (
    calculate_fpl_ratio,
)


def fpl_ratio_for_comparison(tax_unit, period):
    ratio_name = "nm_premium_assistance_fpl_ratio"
    # Track the reporting variable so supplying it updates cached cutoffs.
    supplied_or_reported = tax_unit(ratio_name, period)
    simulation = tax_unit.simulation
    holder = simulation.get_holder(ratio_name)
    if period in holder.get_input_periods(simulation.branch_name):
        return supplied_or_reported
    return tax_unit("nm_premium_assistance_comparison_fpl_ratio", period)


class nm_premium_assistance_comparison_fpl_ratio(Variable):
    value_type = float
    entity = TaxUnit
    label = "Derived income ratio for New Mexico Premium Assistance cutoffs"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NM

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve the derived ratio through Core storage.
        self.dtype = np.float64

    def formula(tax_unit, period, parameters):
        stored_magi = max_(tax_unit("aca_magi", period), 0)
        magi = stored_magi.astype(np.float64)
        # Below $131,072, float32 distinguishes adjacent cent amounts.
        # Recover a cent amount only if it rounds back to the stored MAGI.
        cent_magi = np.round(magi * 100) / 100
        recoverable = (magi < 131_072) & (
            cent_magi.astype(stored_magi.dtype) == stored_magi
        )
        return calculate_fpl_ratio(
            where(recoverable, cent_magi, magi), tax_unit("aca_fpg", period)
        )
