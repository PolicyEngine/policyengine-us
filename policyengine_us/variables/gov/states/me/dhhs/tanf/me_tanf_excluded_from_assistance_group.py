from policyengine_us.model_api import *


class me_tanf_excluded_from_assistance_group(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from the Maine TANF assistance group"
    documentation = "Identifies an excluded SPM unit member for grant sizing, such as a nonrecipient caretaker or State Supplement recipient."
    definition_period = MONTH
