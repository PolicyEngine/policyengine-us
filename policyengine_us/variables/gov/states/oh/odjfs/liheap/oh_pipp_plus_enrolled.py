from policyengine_us.model_api import *


class oh_pipp_plus_enrolled(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Is the household enrolled in Ohio's PIPP Plus for its main heating source?"
    documentation = (
        "Is the utility that supplies the household's main heat on the "
        "Percentage of Income Payment Plan Plus (PIPP Plus)? Enter true only "
        "if it is. If the home uses gas for heat and only electricity is on "
        "the plan, enter false. Also enter false if the main heating source "
        "is oil, propane, kerosene, coal or wood. If you leave this blank, "
        "the model assumes no enrollment."
    )
    defined_for = StateCode.OH
    default_value = False
    reference = (
        # Ohio 2026-2027 guidelines, Appendix XXI, page 75.
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=75",
        "https://liheapch.acf.gov/docs/2027/state-plans/OH_Plan_2027.pdf#page=10",
        # The January 2025 customer FAQ describes the discount without
        # naming the heating source.
        "https://wofb.org/wp-content/uploads/2025/01/ATTACHMENT-2025-5-HEAP-FAQ-for-Customers.pdf#page=1",
    )
