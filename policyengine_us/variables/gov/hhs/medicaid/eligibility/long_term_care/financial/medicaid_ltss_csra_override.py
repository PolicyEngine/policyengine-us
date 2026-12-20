from policyengine_us.model_api import *


class medicaid_ltss_csra_override(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS CSRA dollar override"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Independent per-person CSRA input. Rhode Island's resource test uses "
        "one order for the initial limit and the pending-transfer cap, whether "
        "or not this value is supplied: a nonnegative "
        "medicaid_ltss_csra_cents, then a nonnegative value here, then a "
        "direct medicaid_ltss_csra dollar input, then the calculated "
        "allowance. The resource test uses the cents only when "
        "medicaid_ltss_csra is neither reformed nor abolished and is defined "
        "for the person. Outside Rhode Island, a direct medicaid_ltss_csra "
        "dollar input outranks this value, and either outranks "
        "medicaid_ltss_csra_cents. The reported "
        "medicaid_ltss_csra is a direct medicaid_ltss_csra input, else this "
        "value, else medicaid_ltss_csra_cents, else the calculated allowance, "
        "so in Rhode Island it can differ from the amount the resource test "
        "uses when a caller supplies more than one of these inputs."
    )
