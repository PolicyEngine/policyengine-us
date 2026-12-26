from policyengine_us.model_api import *


class ky_ccap_child_care_worker_income_exclusion(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kentucky CCAP verified and funded child care employment"
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    default_value = False
    defined_for = StateCode.KY
    documentation = (
        "Set this to true when funding is available and the applicant or "
        "responsible adult meets Section 4(1) and has verified employment at "
        "a licensed child care center or certified family child care home. "
        "This also establishes compliance with the activity requirement. "
        "A monthly report applies only to that month. An omitted month "
        "defaults to false, except when the simulation also holds an annual "
        "report for another household. Then a monthly report can carry into "
        "later omitted months, and the annual report can be lost. Entering "
        "all twelve months for everyone avoids both. An annual report sets "
        "every month, so use monthly reports for partial years. For October "
        "2022, report true only for determinations on or after October 24."
    )
    reference = (
        # PDF pages 5-6
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        # Require a verified input for the month.
        return False
