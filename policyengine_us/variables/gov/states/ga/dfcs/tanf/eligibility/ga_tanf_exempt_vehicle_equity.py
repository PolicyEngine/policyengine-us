from policyengine_us.model_api import *


class ga_tanf_exempt_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Fully exempt vehicle equity for Georgia TANF"
    documentation = (
        "Use the unit's available share under section 1505, including deemed "
        "resources. For continuing recipients omit newly acquired vehicles "
        "until the following month. Exclude disability adaptations. "
        "Sum the available nonnegative equity of vehicles used primarily as a "
        "dwelling or more than half the time to produce income. Include "
        "income-producing vehicles during temporary unemployment or inactivity. "
        "Include each vehicle only once."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1515/#exempt-vehicles"
    defined_for = StateCode.GA

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before subtracting large exempt balances.
        self.dtype = np.float64
