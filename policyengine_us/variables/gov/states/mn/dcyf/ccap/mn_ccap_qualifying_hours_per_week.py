from policyengine_us.model_api import *


class mn_ccap_qualifying_hours_per_week(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    quantity_type = STOCK
    unit = "hour"
    label = "Average weekly hours qualifying for Minnesota CCAP at the high-quality provider"
    documentation = (
        "A yearly entry applies in every month. A monthly entry carries forward until updated. "
        "Use the qualifying hours with this provider averaged over two weeks."
    )
    defined_for = StateCode.MN
    reference = "https://www.dhs.state.mn.us/main/groups/manuals/documents/pub/mndhs-063513.pdf#page=272"
