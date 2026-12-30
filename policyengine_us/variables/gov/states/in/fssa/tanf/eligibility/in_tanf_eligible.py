from policyengine_us.model_api import *


class in_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Indiana TANF eligible"
    definition_period = MONTH
    reference = (
        "https://iar.iga.in.gov/code/2026/470/10.3",
        "https://www.in.gov/fssa/dfr/files/2400.pdf#page=29",
    )
    defined_for = StateCode.IN

    def formula(spm_unit, period, parameters):
        # Demographic eligibility - use federal baseline
        # Per IC 12-14-1-0.5 and 470 IAC 10.3-3
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)

        # In a mixed unit, the person meeting the demographic requirement
        # must participate unless the caretaker qualifies alone (FSSA 2414.05.00).
        person = spm_unit.members
        participating = person("in_tanf_is_participating_member", period)
        qualifying_member = ~spm_unit.any(~participating) | spm_unit.any(
            participating & person("is_person_demographic_tanf_eligible", period)
        )

        # Income eligibility - state-specific
        income_eligible = spm_unit("in_tanf_income_eligible", period)

        # Resources eligibility - state-specific
        # Per 470 IAC 10.3-3-6
        resources_eligible = spm_unit("in_tanf_resources_eligible", period)

        return (
            demographic_eligible
            & (qualifying_member | spm_unit("in_tanf_caretaker_only", period))
            & income_eligible
            & resources_eligible
        )
