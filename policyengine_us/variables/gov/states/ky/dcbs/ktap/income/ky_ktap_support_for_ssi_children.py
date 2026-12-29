from policyengine_us.model_api import *


class ky_ktap_support_for_ssi_children(Variable):
    value_type = float
    entity = SPMUnit
    label = "Child support paid to Kentucky K-TAP members for children receiving SSI"
    documentation = (
        "Enter it if only some of the children receive SSI. If every child does, "
        "all support that the members receive is taken to be for them."
    )
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIII.pdf#page=135"
    )
    defined_for = StateCode.KY
