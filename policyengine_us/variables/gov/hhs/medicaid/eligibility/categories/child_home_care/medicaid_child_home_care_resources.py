from policyengine_us.model_api import *


class medicaid_child_home_care_resources(Variable):
    value_type = float
    entity = Person
    label = "Child-only countable resources for Medicaid home care"
    definition_period = YEAR
    unit = USD
    reference = ("https://www.ecfr.gov/current/title-42/section-435.225",)
    documentation = "State-defined countable resources at assessment. Exclude parental resources and any state-specific exclusions. A negative value means unknown."
    default_value = -1
