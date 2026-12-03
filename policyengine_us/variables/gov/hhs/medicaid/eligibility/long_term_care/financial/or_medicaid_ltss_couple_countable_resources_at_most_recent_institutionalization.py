from policyengine_us.model_api import *


class or_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization(
    Variable
):
    value_type = float
    entity = Person
    label = "Oregon Medicaid LTSS couple countable resources at most recent continuous period of care"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Combined countable resources of the couple at the beginning of the "
        "most recent continuous period of care under OAR 461-160-0580(2)(a). "
        "The default -1 falls back to "
        "medicaid_ltss_couple_countable_resources_at_first_institutionalization "
        "for single-period institutional stays; supply a nonnegative value to "
        "model a readmission after a break in care."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0580",
    )
