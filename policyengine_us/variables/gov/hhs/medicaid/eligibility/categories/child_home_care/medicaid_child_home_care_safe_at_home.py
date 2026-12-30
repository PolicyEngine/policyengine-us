from policyengine_us.model_api import *


class medicaid_child_home_care_safe_at_home(Variable):
    value_type = bool
    entity = Person
    label = "Home care is appropriate for the child"
    definition_period = YEAR
    reference = ("https://www.ecfr.gov/current/title-42/section-435.225",)
    documentation = "Report a verified finding that the plan meets the child’s needs safely outside an institution."
