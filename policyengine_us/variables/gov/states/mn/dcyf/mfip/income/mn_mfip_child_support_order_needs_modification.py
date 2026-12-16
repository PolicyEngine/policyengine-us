from policyengine_us.model_api import *


class mn_mfip_child_support_order_needs_modification(Variable):
    value_type = bool
    entity = Person
    label = "Minnesota MFIP child support payer's finances changed and no petition was filed"
    documentation = (
        "Whether the payer's financial circumstances changed after the child "
        "support order was entered and the payer has not petitioned to modify it."
    )
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = "https://www.revisor.mn.gov/statutes/1998/cite/256J.21"
