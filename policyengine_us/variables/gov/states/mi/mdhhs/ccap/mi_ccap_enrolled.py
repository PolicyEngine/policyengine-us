from policyengine_us.model_api import *


class mi_ccap_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Currently enrolled in Michigan CDC"
    documentation = (
        "Whether the family was already receiving CDC when the month began. "
        "To carry the family contribution forward from an earlier "
        "determination, report each month since then and the income in it, "
        "with the application month as false. In a simulation with several "
        "families, report the same months and income years for all of them, "
        "because what only some report reads as false or zero for the others."
    )
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=17"
    )
