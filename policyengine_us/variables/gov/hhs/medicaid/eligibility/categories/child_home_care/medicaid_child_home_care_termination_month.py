from policyengine_us.model_api import *


class medicaid_child_home_care_termination_month(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "First month after early termination of child home care Medicaid"
    documentation = (
        "Enter the first uncovered month following loss of residence, death, "
        "voluntary closure or an agency finding of erroneous eligibility. "
        "Zero means no early closure. Higher income and changes in disability "
        "alone do not end the protected period."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.926",
        # CMS SHO 25-001, PDF pages 4-5 and 24, Q16.
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=24",
    )
