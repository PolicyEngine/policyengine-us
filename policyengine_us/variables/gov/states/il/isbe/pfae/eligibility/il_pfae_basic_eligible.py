from policyengine_us.model_api import *


class il_pfae_basic_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets basic eligibility for Illinois PFAE"
    definition_period = YEAR
    reference = (
        "https://www.isbe.net/Documents/Preschool_for_All_Implementation_Manual.pdf#page=73",
        "https://idec.illinois.gov/forproviders/preschool-for-all.html",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf",
    )
    defined_for = StateCode.IL

    def formula(person, period, parameters):
        age_eligible = person("il_pfae_age_eligible_child", period)
        p = parameters(period).gov.states.il.isbe.income
        fpg = person.spm_unit("spm_unit_fpg", period)
        income = person.spm_unit("il_pfae_countable_income", period)
        income_eligible = income <= fpg * p.income_limit_rate

        # One child can be homeless in a family that has a home.
        is_homeless = person.household("is_homeless", period) | person(
            "is_homeless_child", period
        )
        # Match the December snapshot in il_pfae_has_highest_priority_factor.
        # The annual model does not resolve part-year foster placements.
        december = period.get_subperiods(MONTH)[-1]
        in_foster_care = person("is_in_foster_care", december)
        return age_eligible & (is_homeless | in_foster_care | income_eligible)
