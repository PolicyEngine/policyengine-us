from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tn.dhs.ff._assistance_unit import (
    is_dependent_child,
    receives_ssi,
)


class tn_ff_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Tennessee Families First eligible"
    definition_period = MONTH
    reference = "https://www.tn.gov/humanservices/for-families/families-first-tanf/families-first-eligibility-information.html"
    defined_for = StateCode.TN

    def formula(spm_unit, period, parameters):
        # Must meet demographic requirements (minor child with parent/relative)
        # Use federal demographic eligibility directly
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)

        # Tennessee TANF State Plan (2024), p. 2, also covers caretakers
        # whose only dependent child receives SSI.
        person = spm_unit.members
        member = person("tn_ff_is_assistance_unit_member", period)
        qualifying_member = member & person(
            "is_person_demographic_tanf_eligible", period
        )
        child = is_dependent_child(person, period, parameters)
        ssi_child = child & receives_ssi(person, period)
        has_member = spm_unit.any(member) & spm_unit.any(qualifying_member | ssi_child)

        # Must meet income eligibility
        income_eligible = spm_unit("tn_ff_income_eligible", period)

        # Must meet resource eligibility
        resources_eligible = spm_unit("tn_ff_resources_eligible", period)

        # All requirements must be met
        return demographic_eligible & has_member & income_eligible & resources_eligible
