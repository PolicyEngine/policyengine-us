from policyengine_us.model_api import *


class medicaid_child_home_care_effective_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Effective month of a confirmed child Medicaid home care award"
    documentation = (
        "Enter the start month of an approved 12-month continuous eligibility "
        "period or renewal in the year it begins. Zero means no known award. "
        "Exclude retroactive or presumptive months and pending applications. "
        "Use monthly decisions for other waiver terms or multiple periods."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_12",
        "https://www.ecfr.gov/current/title-42/section-435.926",
        # CMS SHO 25-001, PDF pages 6-8 and 24, Q16.
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=24",
        "https://rules.sos.ri.gov/Regulations/Part/210-50-10-3",
    )
