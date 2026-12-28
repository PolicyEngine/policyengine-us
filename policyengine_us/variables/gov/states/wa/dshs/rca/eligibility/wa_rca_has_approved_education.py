from policyengine_us.model_api import *


class wa_rca_has_approved_education(Variable):
    value_type = bool
    entity = Person
    label = "Education under an approved Washington RCA employability plan"
    documentation = (
        "Whether the person's current education qualifies under a DSHS-approved "
        "employability plan. Qualifying professional relicensing training is for "
        "employed refugees, lasts at most one year, and must be likely to lead to "
        "relicensing."
    )
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-IV/part-400/subpart-F/section-400.81",
        "https://www.dshs.wa.gov/family-food-and-housing-services/cash-assistance/refugee-cash-assistance",
    )
