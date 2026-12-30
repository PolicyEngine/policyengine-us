from policyengine_us.model_api import *


class medicaid_child_home_care_state_review_met(Variable):
    value_type = bool
    entity = Person
    label = "State review for Medicaid child home care is satisfied"
    definition_period = YEAR
    reference = ("https://www.ecfr.gov/current/title-42/section-435.225",)
    documentation = "Report a verified home or community placement, required approvals and any state-specific prerequisites. These include parental or alternative coverage screens where required, appropriate residence and plan of care, waiver unavailability or unsuitability in Alaska, the nursing level finding in Nevada, and medical fragility and physician orders in South Dakota. Do not use for a waiver slot, a pending application or a disability finding alone."
