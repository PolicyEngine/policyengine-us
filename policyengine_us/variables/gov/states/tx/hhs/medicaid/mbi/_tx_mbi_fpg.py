from policyengine_us.model_api import MONTHS_IN_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def tx_mbi_monthly_fpg(period, parameters):
    """Use the one-person poverty guideline in force for the budget month."""
    update_month = parameters(period).gov.states.tx.hhs.medicaid.mbi.fpg_update_month
    lag = period.start.month < update_month
    return fpg(1, "CONTIGUOUS_US", period, parameters, year_lag=lag) / MONTHS_IN_YEAR
