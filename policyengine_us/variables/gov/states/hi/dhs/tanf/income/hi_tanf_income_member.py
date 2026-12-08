from policyengine_us.model_api import *


class hi_tanf_income_member(Variable):
    value_type = bool
    entity = Person
    label = "Person whose income Hawaii TANF counts"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=18",
    )
    defined_for = StateCode.HI
    documentation = "For pregnancy-only applications a co-resident spouse in the same SPM unit represents the married father. Supply separate marital units for unmarried adults."

    def formula(person, period, parameters):
        pregnancy_only = person.spm_unit("hi_tanf_pregnancy_only", period)
        pregnant = person("hi_tanf_pregnant_applicant", period)
        marital = person.marital_unit
        household_id = person.household.reference_entity.members_entity_id
        spm_id = person.spm_unit.reference_entity.members_entity_id
        resident_spouse = (
            (marital.nb_persons() == 2)
            & (marital.min(household_id) == marital.max(household_id))
            & (marital.min(spm_id) == marital.max(spm_id))
            & marital.any(pregnant)
        )
        return ~pregnancy_only | pregnant | resident_spouse
