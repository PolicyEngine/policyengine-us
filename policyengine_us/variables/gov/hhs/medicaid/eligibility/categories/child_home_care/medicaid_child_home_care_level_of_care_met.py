from policyengine_us.model_api import *


class medicaid_child_home_care_level_of_care_met(Variable):
    value_type = bool
    entity = Person
    label = "Child meets the state institutional level of care standard"
    definition_period = YEAR
    reference = ("https://www.ecfr.gov/current/title-42/section-435.225",)
    documentation = "An agency assessment establishes the applicable hospital, nursing facility or intermediate care standard, or a qualifying risk determination under the state option."
