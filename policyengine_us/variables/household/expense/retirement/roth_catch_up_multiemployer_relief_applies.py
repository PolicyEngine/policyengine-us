from policyengine_us.model_api import *


class roth_catch_up_multiemployer_relief_applies(Variable):
    value_type = bool
    entity = Person
    label = "Multiemployer plan transition relief applies to Roth catch-up"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Common relief for employer plans sharing the same status. A section "
        "414(f) plan qualifies if it permits pretax catch-up and its "
        "final qualifying collective bargaining agreement was still in effect "
        "at the start of the contribution year. Use the termination date of "
        "the last agreement in effect on November 17, 2025, disregarding "
        "subsequent extensions. Use roth_catch_up_multiemployer_plan_relief to "
        "report different status by plan."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=27"
    )
