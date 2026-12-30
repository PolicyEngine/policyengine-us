from policyengine_us.model_api import *


class medicaid_child_home_care_cost_effective(Variable):
    value_type = bool
    entity = Person
    label = "Child home care meets the state cost comparison"
    definition_period = YEAR
    reference = ("https://www.ecfr.gov/current/title-42/section-435.225",)
    documentation = "Report the agency determination for the applicable comparison period, including any requirement for strictly lower cost. In Nevada the home estimate must be lower. Use the state assessment when comparison methods differ."
