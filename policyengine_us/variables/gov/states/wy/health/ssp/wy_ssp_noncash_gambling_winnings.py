from policyengine_us.model_api import *


class wy_ssp_noncash_gambling_winnings(Variable):
    value_type = float
    entity = Person
    label = "Annual noncash gambling winnings for Wyoming State Supplemental Payments"
    definition_period = YEAR
    unit = USD
    documentation = (
        "The value included in gambling_winnings for in-kind prizes with no "
        "cash option. It has no effect on the payment, because Wyoming EOM "
        "M200 counts money received. The input remains so that earlier "
        "calculations with it still run."
    )
    reference = (
        "https://ecom.wyo.gov/m200-definition-of-terms",
        "https://www.irs.gov/taxtopics/tc419",
    )
