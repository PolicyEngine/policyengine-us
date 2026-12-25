from policyengine_us.model_api import *


class or_erdc_filing_group_override(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = -1
    label = "Oregon ERDC filing group membership input"
    documentation = (
        "Leave at -1 to infer membership, enter 0 to exclude a person, or "
        "give all members of each application the same positive number "
        "within their SPM unit. Number applications starting at 1."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )
