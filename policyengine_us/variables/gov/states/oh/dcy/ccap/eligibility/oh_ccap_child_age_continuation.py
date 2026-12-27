from policyengine_us.model_api import *


class oh_ccap_child_age_continuation(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Ohio CCAP child qualifies for age continuation this month"
    documentation = (
        "The child qualified at application and reached the applicable age "
        "limit during the current eligibility period. Set to false at "
        "redetermination even if a sibling continues to receive care."
    )
    defined_for = StateCode.OH
    reference = (
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/2/16/5180$2-16-02_20231102.pdf#page=4",
        "https://codes.ohio.gov/assets/laws/administrative-code/authenticated/5180/6/1/5180$6-1-02_20251102.pdf#page=5",
    )
