from policyengine_us.model_api import *


class tx_ottanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Texas One-Time TANF (OTTANF)"
    definition_period = MONTH
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2420-eligibility-requirements#A2421",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2420-eligibility-requirements#A2421.1",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-2430-who-not-eligible#A2431",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        crisis = spm_unit("tx_ottanf_crisis_criteria", period)
        if not crisis.any():
            return crisis
        can_apply = crisis & ~spm_unit("is_tanf_enrolled", period)
        if not can_apply.any():
            return can_apply

        # Regular TANF eligibility already requires a qualifying child.
        regular_tanf_eligible = spm_unit("tx_tanf_eligible", period)

        # Must be eligible for at least $10 grant
        payment_standard = spm_unit("tx_tanf_payment_standard", period)
        countable_income = spm_unit("tx_tanf_countable_income", period)
        potential_grant = payment_standard - countable_income

        p = parameters(period).gov.states.tx.tanf
        eligible_for_min_grant = potential_grant >= p.minimum_grant

        person = spm_unit.members
        adult = person("is_adult", period.this_year)
        meets_citizenship = person("is_citizen_or_legal_immigrant", period.this_year)
        ineligible_adult = person.household.any(adult & ~meets_citizenship)
        all_adults_qualify = ~spm_unit.any(ineligible_adult)

        return (
            regular_tanf_eligible
            & eligible_for_min_grant
            & can_apply
            & all_adults_qualify
        )
