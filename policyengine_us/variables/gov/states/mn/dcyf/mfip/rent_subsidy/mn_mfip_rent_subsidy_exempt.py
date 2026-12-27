from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.dcyf.mfip._grant import is_caregiver


class mn_mfip_rent_subsidy_exempt(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Minnesota MFIP counts no rent subsidy because of an exemption"
    documentation = (
        "A federal rent subsidy doesn't count, and the family can get the housing "
        "assistance grant, if a member is aged 60 or older, or a caregiver is "
        "incapable of self-care or meets the SSI disability criteria. The law also "
        "exempts a caregiver with another certified incapacity that severely "
        "limits work, or one who is needed at home to care for somebody. Only "
        "mn_mfip_reported_rent_subsidy_exemption shows these, and it decides where "
        "it is entered. The exemption for a parent on SSI isn't here, because the "
        "rule never applies in the model to a family with an SSI recipient."
    )
    definition_period = YEAR
    reference = "https://www.revisor.mn.gov/statutes/cite/142G.31#stat.142G.31.6"
    defined_for = StateCode.MN

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        p = parameters(period).gov.states.mn.dcyf.mfip.housing_assistance_grant
        elderly = person("age", period) >= p.subsidy_exempt_age
        incapacitated = person("is_incapable_of_self_care", period) | person(
            "meets_ssi_disability_criteria", period
        )
        caregiver = is_caregiver(spm_unit, period, parameters)
        shown = spm_unit.any(elderly | (caregiver & incapacitated))
        reported = spm_unit("mn_mfip_reported_rent_subsidy_exemption", period)
        exemption = reported.possible_values
        return where(
            reported == exemption.NOT_STATED, shown, reported == exemption.EXEMPT
        )
