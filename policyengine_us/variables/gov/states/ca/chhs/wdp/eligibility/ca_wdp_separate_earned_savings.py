from policyengine_us.model_api import *


class ca_wdp_separate_earned_savings(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = (
        "California Working Disabled Program retained earnings in a separate account"
    )
    documentation = "Report retained earnings already included in personal resources and kept identifiable and uncommingled during participation under WIC section 14007.9(b)(4)."
    definition_period = YEAR
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.9.&lawCode=WIC",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/medi-cal/non-magi/250-percent-wdp.html",
    )
