from policyengine_core.periods import instant
from policyengine_us.model_api import *


class ky_ccap_child_care_worker_income_exclusion(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kentucky CCAP child care worker income exclusion applies"
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.KY
    documentation = (
        "Set this to true when funding is available and the applicant or "
        "responsible adult meets Section 4(1) and has verified employment at "
        "a licensed child care center or certified family child care home. "
        "This also establishes compliance with the activity requirement. "
        "Report this separately for each month. "
        "In October 2022, the exclusion applies to determinations from "
        "October 24 onward."
    )
    reference = (
        # PDF pages 5-6
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13685/document.engrossed.pdf#page=5",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        # Require a verified input for the month.
        return False


def child_care_worker_exclusion_applies(spm_unit, period):
    # The October 2022 input covers determinations on or after October 24.
    return spm_unit("ky_ccap_child_care_worker_income_exclusion", period) & (
        period.stop >= instant("2022-10-24")
    )
