from policyengine_us.model_api import *


class bond_assets(Variable):
    value_type = float
    entity = Person
    label = "Bond assets"
    documentation = (
        "Value of bonds and government securities. Imputed from SIPP TVAL_BOND."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501140240",
        "https://secure.ssa.gov/poms.nsf/lnx/0501140250",
    )

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents in asset balances around million-dollar limits.
        self.dtype = np.dtype(np.float64)
