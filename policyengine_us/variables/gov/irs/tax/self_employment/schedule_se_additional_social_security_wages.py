from policyengine_us.model_api import *


class schedule_se_additional_social_security_wages(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Additional Social Security tips and wages on Schedule SE"
    documentation = """
    Enter this person's tips from Form 4137 and wages from Form 8919
    on Schedule SE lines 8b and 8c. Exclude wages already counted on line
    8a. This entry reduces the remaining Social Security wage base for
    self-employment only. Report tax on those wages separately.
    """
    reference = (
        "https://uscode.house.gov/us/usc/t26/s1402/#b",
        "https://www.irs.gov/pub/irs-prior/f1040sse--2025.pdf#page=1",
    )
