from policyengine_us.model_api import *


class ky_ccap_is_applicant_or_responsible_adult(Variable):
    value_type = int
    default_value = 0
    entity = Person
    label = "Kentucky CCAP applicant or responsible adult"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    defined_for = StateCode.KY
    documentation = (
        "Report 1 for the applicant, another resident natural or adoptive "
        "parent of the child who needs care, a stepparent or the spouse of a "
        "caregiver acting in loco parentis. Report 2 for a non-caregiver, "
        "such as a grown child of the applicant. Zero or a blank leaves the "
        "role unknown. Parent links, own-child counts and tax roles then "
        "help identify the caregivers. When relationships are ambiguous, "
        "report both roles, including for spouses filing separately. A "
        "monthly entry applies to that month and takes priority over a "
        "report for the year."
    )
    reference = (
        # PDF pages 1-3
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=1",
        # PDF pages 1-3
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Missing months must not inherit the previous month's report.
        return 0
