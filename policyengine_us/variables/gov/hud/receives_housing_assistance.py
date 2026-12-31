from policyengine_us.model_api import *


class receives_housing_assistance(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Currently receives housing assistance"
    documentation = (
        "Currently receives housing assistance. In the Georgia DCA service area "
        "the family then keeps its earlier voucher payment standard for two years "
        "after a decrease, on the assumption that its contract began before the "
        "decrease."
    )
    definition_period = YEAR
