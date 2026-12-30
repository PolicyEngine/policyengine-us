from policyengine_us.model_api import *


class medicaid_other_group_part_b_first_dual_date(Variable):
    value_type = date
    entity = Person
    label = (
        "First concurrent eligibility date for other-group Medicaid and Medicare Part B"
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-407.47#p-407.47(d)",
        "https://www.cms.gov/files/document/chapter-1-program-overview-and-policy.pdf#page=44",
    )
    documentation = "For a new buy-in under an established agreement, report the first date of concurrent eligibility for this spell. Carry the date into the following year for a late start. Omit for a continuing agreement or unknown date. A gap in observed coverage does not by itself establish a new initial entitlement."
