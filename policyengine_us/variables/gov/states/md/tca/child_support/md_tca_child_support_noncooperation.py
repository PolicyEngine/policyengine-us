from policyengine_us.model_api import *


class md_tca_child_support_noncooperation(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland TCA child support noncooperation without good cause"
    documentation = "Whether an adult member or minor parent of the Maryland Temporary Cash Assistance unit has been found not to cooperate with child support requirements without adequate reason or good cause, after the conciliation period and adverse action notice."
    definition_period = MONTH
    defined_for = StateCode.MD
    default_value = False
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-312&enactments=false",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.10.aspx",
    )
