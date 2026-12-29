from policyengine_us.model_api import *


class snap(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = (
        "SNAP benefit: the regular benefit plus any emergency allotment and DC's "
        "temporary local benefit"
    )
    label = "SNAP allotment"
    reference = "https://www.law.cornell.edu/uscode/text/7/2017#a"
    unit = USD
    defined_for = "takes_up_snap_if_eligible"
    adds = ["snap_if_takes_up"]
