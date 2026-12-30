from policyengine_us.model_api import *


class hi_ccap_has_court_ordered_child_care_plan(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.HI
    label = "Hawaii CCAP court-ordered child care plan"
    documentation = (
        "A court-ordered child or family case plan specifies child care for "
        "the child receiving protective services. General court supervision "
        "or a need for services alone does not establish this condition. "
        "This entry applies to every child receiving protective services in "
        "the home. If the plan covers only one child, enter "
        "hi_ccap_court_ordered_protective_care for each child instead."
    )
    reference = (
        "https://humanservices.hawaii.gov/bessd/files/2021/09/CHAPTER-17-798.3-Child-Care-Payments.pdf#page=19",
        "https://humanservices.hawaii.gov/bessd/files/2025/07/Family-receiving-CPS-services-CCS-Checklist-REV-6-2025.pdf#page=1",
    )
