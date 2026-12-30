from policyengine_us.model_api import *


class ca_wdp_approved_unemployment(Variable):
    entity = Person
    value_type = bool
    label = "California Working Disabled Program approved temporary unemployment month"
    documentation = "Report only the authorized months of an existing member’s election within the 26-week allowance of WIC section 14007.9(a)(2)."
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=14007.9.&lawCode=WIC",
        "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/medi-cal/non-magi/250-percent-wdp.html",
    )

    def formula(person, period, parameters):
        # A single approval or review does not repeat in later months.
        return False
