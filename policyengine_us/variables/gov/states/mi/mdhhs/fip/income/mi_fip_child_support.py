from policyengine_us.model_api import *


class mi_fip_child_support(Variable):
    value_type = float
    entity = Person
    label = "Michigan FIP child support received in the month"
    documentation = (
        "One twelfth of child_support_received unless entered. Enter the "
        "month's amount when support differs between months. "
        "If one household in a run enters it, the others read zero, so enter it "
        "for all of them."
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.MI
    # PDF pages 7-11
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/503.pdf#page=7"
    )
    adds = ["child_support_received"]
