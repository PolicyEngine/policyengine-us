from policyengine_us.model_api import *


class mn_mfip_rent_subsidy_unclear(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Nothing shows whether MFIP counts a Minnesota family's rent subsidy"
    documentation = (
        "Such a family keeps the regular SNAP calculation and its whole MFIP cash, "
        "and gets no housing assistance grant. There are two cases. In the first, "
        "only the model says that the family has a rent subsidy, because take-up of "
        "housing assistance defaults to true. Enter receives_housing_assistance or "
        "is_in_public_housing as true, or enter "
        "takes_up_housing_assistance_if_eligible. In the second, the family has a "
        "rent subsidy and a disabled member. The subsidy doesn't count if a "
        "certified incapacity severely limits a caregiver's work, or if a "
        "caregiver is needed at home to care for the disabled member. Enter "
        "mn_mfip_rent_subsidy_exempt."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        def is_entered(variable):
            return has_input_for_period(spm_unit.simulation, variable, period)

        subsidized = spm_unit("mn_mfip_has_rent_subsidy", period)
        exempt = spm_unit("mn_mfip_rent_subsidy_exempt", period)

        reported = spm_unit("receives_housing_assistance", period) | spm_unit.household(
            "is_in_public_housing", period
        )
        aid_is_entered = is_entered(
            "takes_up_housing_assistance_if_eligible"
        ) or is_entered("housing_assistance")
        only_modeled = ~reported & (not aid_is_entered)

        person = spm_unit.members
        disabled = spm_unit.any(
            person("is_disabled", period)
            | person("is_incapable_of_self_care", period)
            | person("meets_ssi_disability_criteria", period)
        )
        may_be_exempt = disabled & (not is_entered("mn_mfip_rent_subsidy_exempt"))
        return subsidized & ~exempt & (only_modeled | may_be_exempt)
