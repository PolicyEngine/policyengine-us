from policyengine_us.model_api import *


class ga_tanf_disregarded_vehicle_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Georgia TANF vehicle equity disregarded before exemptions"
    documentation = (
        "Enter only amounts included in ga_tanf_vehicle_equity. For a continuing "
        "recipient, disregard the equity of vehicles acquired this month until "
        "next month. For other vehicles, disregard the value of disability "
        "adaptations. Do not deduct either amount twice. Report zero when the "
        "total already reflects both adjustments. Calculate exempt equity, "
        "the largest vehicles and work status after these adjustments."
    )
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    reference = (
        "https://pamms.dhs.ga.gov/dfcs/tanf/1505/#acquisition-of-a-resource",
        "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=244",
    )
    defined_for = StateCode.GA

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        self.dtype = np.float64
