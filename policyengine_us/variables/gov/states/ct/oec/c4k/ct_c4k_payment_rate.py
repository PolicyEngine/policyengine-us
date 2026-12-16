from policyengine_us.model_api import *


class ct_c4k_payment_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible_child"
    label = "Connecticut Care 4 Kids weekly payment rate per child"
    reference = "https://www.ctoec.org/care-4-kids-regulations/#rates"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k
        provider_type = person("ct_c4k_provider_type", period)
        types = provider_type.possible_values
        care_level = person("ct_c4k_care_level", period)
        region = person.household("ct_c4k_region", period)
        age_group = person("ct_c4k_age_group", period)

        weekly_rate = select(
            [
                provider_type == types.CENTER,
                provider_type == types.FAMILY,
                provider_type == types.RELATIVE,
                provider_type == types.RECREATIONAL,
            ],
            [
                p.rate.center[care_level][region][age_group],
                p.rate.family[care_level][region][age_group],
                p.rate.relative[care_level][region][age_group],
                p.rate.recreational[care_level][region][age_group],
            ],
            default=p.rate.center[care_level][region][age_group],
        )

        special_needs, approved_cost_bonus, rate_bonus = payment_rate_factors(
            person, period, p
        )
        return weekly_rate * special_needs * (1 + approved_cost_bonus + rate_bonus)


def payment_rate_factors(person, period, p):
    """Return the special needs multiplier and two accreditation bonus rates."""
    approved = person("ct_c4k_special_needs_supplement_approved", period)
    special_needs = 1 + where(approved, p.special_needs_supplement, 0)

    provider_type = person("ct_c4k_provider_type", period)
    types = provider_type.possible_values
    accreditation = person("ct_c4k_provider_accreditation", period)
    accreditor = accreditation.possible_values
    legacy_center = (accreditation == accreditor.UNSPECIFIED) & person(
        "ct_c4k_provider_accredited", period
    )
    ordinary_naeyc = (accreditation == accreditor.NAEYC) | legacy_center
    center_accredited = (provider_type == types.CENTER) & (
        (ordinary_naeyc & (not p.naeyc_accreditation_plus_required))
        | (accreditation == accreditor.NAEYC_PLUS)
        | (accreditation == accreditor.COA)
        | (accreditation == accreditor.NEASC)
    )
    family_accredited = (provider_type == types.FAMILY) & (
        accreditation == accreditor.NAFCC
    )

    # The standard center incentive is based on approved cost. The center
    # quality bonus uses the rate with the special needs supplement, and the
    # NAFCC bonus uses the tariff before the special needs supplement.
    approved_cost_bonus = where(center_accredited, p.accreditation_bonus, 0)
    rate_bonus = select(
        [center_accredited, family_accredited],
        [
            max_(p.center_accreditation_bonus - p.accreditation_bonus, 0),
            p.family_accreditation_bonus / special_needs,
        ],
        default=0,
    )
    return special_needs, approved_cost_bonus, rate_bonus
