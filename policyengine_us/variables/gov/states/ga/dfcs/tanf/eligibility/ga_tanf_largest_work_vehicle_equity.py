from policyengine_us.model_api import *


class ga_tanf_largest_work_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Largest available equity of a work vehicle for Georgia TANF"
    documentation = (
        "Use the unit's available share under section 1505, including deemed "
        "resources. For continuing recipients omit newly acquired vehicles "
        "until the following month. Exclude disability adaptations. "
        "Enter the highest nonnegative available equity among individual "
        "operable, nonexempt vehicles used to seek, accept or continue "
        "employment or to attend training or school in preparation for "
        "employment. Include vehicles during temporary interruptions."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1515/#exclusions"
    defined_for = StateCode.GA

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve cents before subtracting large exempt balances.
        self.dtype = np.float64
