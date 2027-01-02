from policyengine_us.model_api import *


class ky_ccap_child_care_worker_income_exclusion(Variable):
    value_type = bool
    entity = Person
    label = "Kentucky CCAP verified and funded child care employment"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    default_value = False
    defined_for = StateCode.KY
    documentation = (
        "Report true for a caregiver with verified employment at a licensed "
        "child care center or certified family child care home when funding "
        "is available and Section 4(1) is met. A monthly report applies only "
        "to that month and takes priority over a report for the year. For "
        "October 2022, report true only for determinations from October 24."
    )
    reference = (
        # PDF pages 5-6
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=6",
    )

    def formula(person, period, parameters):
        # Require a verified input for the month.
        return False
