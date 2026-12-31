from policyengine_us.model_api import *


class MultiemployerPlanRelief(Enum):
    UNSPECIFIED = "Use common plan relief"
    NEITHER = "Neither plan"
    K401_ONLY = "401(k) only"
    K403B_ONLY = "403(b) only"
    BOTH = "Both plans"


class roth_catch_up_multiemployer_plan_relief(Variable):
    value_type = Enum
    possible_values = MultiemployerPlanRelief
    default_value = MultiemployerPlanRelief.UNSPECIFIED
    entity = Person
    label = "Employer plans eligible for Roth catch-up multiemployer relief"
    definition_period = YEAR
    documentation = (
        "Select the employer plans that permit pretax catch-up under the "
        "multiemployer transition rule. The default uses the common relief "
        "input. Select neither to override common relief for both plans."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2025-09-16/pdf/2025-17865.pdf#page=27"
    )


def multiemployer_relief_applies(person, period, plan):
    relief = person("roth_catch_up_multiemployer_plan_relief", period)
    options = relief.possible_values
    return where(
        relief == options.UNSPECIFIED,
        person("roth_catch_up_multiemployer_relief_applies", period),
        (relief == plan) | (relief == options.BOTH),
    )
