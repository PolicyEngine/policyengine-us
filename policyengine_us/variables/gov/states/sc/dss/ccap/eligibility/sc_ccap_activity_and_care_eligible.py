from policyengine_us.model_api import *


class sc_ccap_activity_and_care_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets South Carolina CCAP activity and care requirements"
    definition_period = MONTH
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=59",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=62",
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=89",
    )

    def formula(person, period, parameters):
        spm_unit = person.spm_unit
        activity = spm_unit("sc_ccap_activity_eligible", period)
        standard = person("sc_ccap_meets_minimum_care_hours", period)
        # Use the reported care schedule for active TANF participants who
        # satisfy the modeled activity check.
        tanf_care = spm_unit("is_tanf_enrolled", period) & person(
            "sc_ccap_in_care", period
        )
        protected = person("sc_ccap_protected_care_hours", period) > 0
        return (activity & (standard | tanf_care)) | protected
