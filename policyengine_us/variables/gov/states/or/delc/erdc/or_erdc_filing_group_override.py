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
        "within their SPM unit. Number applications starting at 1. If you "
        "enter a number for one person, enter one for everyone in the SPM "
        "unit: inferred numbers also start at 1, so a family left at -1 can "
        "be joined to the family numbered 1. Give two families who expect a "
        "child together the same number, because the unborn child's other "
        "parent isn't an input. Give a young parent and her child their own "
        "number when she applies for herself and her parent is in the "
        "inferred group."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )
