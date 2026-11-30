from policyengine_us.model_api import *


class roth_catch_up_multiemployer_relief_applies(Variable):
    value_type = bool
    entity = Person
    label = "Multiemployer plan transition relief applies to Roth catch-up"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Whether the section 414(f) plan permits pretax catch-up and its "
        "final qualifying collective bargaining agreement was still in effect "
        "at the start of the contribution year. Use the termination date of "
        "the last agreement in effect on November 17, 2025, disregarding "
        "subsequent extensions."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=27"
    )
