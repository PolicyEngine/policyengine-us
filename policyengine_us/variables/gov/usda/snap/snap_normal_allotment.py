from policyengine_us.model_api import *


class snap_normal_allotment(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = (
        "Regular SNAP benefit: the maximum allotment minus the expected food "
        "contribution, or the minimum benefit if that is higher"
    )
    label = "SNAP normal allotment"
    reference = "https://uscode.house.gov/us/usc/t7/s2017/#a"
    unit = USD
    defined_for = "is_snap_eligible"

    adds = ["snap_allotment_before_eligibility"]
