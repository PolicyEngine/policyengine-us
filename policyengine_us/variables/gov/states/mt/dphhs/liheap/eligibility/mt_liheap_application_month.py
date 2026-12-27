from policyengine_us.model_api import *


class mt_liheap_application_month(Variable):
    value_type = int
    entity = SPMUnit
    label = "Montana LIHEAP application month"
    unit = "month"
    definition_period = YEAR
    default_value = 4
    documentation = (
        "Calendar month of application (1–12) in the simulation year. "
        "When unknown, assume April, the last regular month of the heating "
        "season ending in that year."
    )
    reference = (
        "https://rules.mt.gov/policy-library-documents/application/pdf/fa158b2cdbf766e585e1fbf5811523e0dff4e760111590ae75d0456ee81551ad#page=2",
        # PDF pages 31-33
        "https://dphhs.mt.gov/assets/hcsd/liheap/LIHEAPmanual.pdf#page=31",
    )
