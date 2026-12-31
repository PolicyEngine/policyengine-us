from policyengine_us.model_api import *


class ct_c4k_payment_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "ct_c4k_eligible_child"
    label = "Connecticut Care 4 Kids weekly payment rate per child"
    reference = (
        "https://www.ctoec.org/care-4-kids-regulations/#rates",
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749Section_17b-749-13/",
        "https://www.ctoec.org/forms-documents/naeyc-accreditation-and-transmittal-12-2025.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.oec.c4k
        provider_type = person("ct_c4k_provider_type", period)
        types = provider_type.possible_values
        care_level = person("ct_c4k_care_level", period)
        region = person("ct_c4k_provider_region", period)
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

        # The state pays the supplement only after it approves the request.
        has_supplement = person("is_disabled", period.this_year) & person(
            "ct_c4k_special_needs_supplement_approved", period
        )
        supplement = where(has_supplement, p.special_needs_supplement, 0)
        is_accredited = person("ct_c4k_provider_accredited", period)
        bonus = where(is_accredited, p.accreditation_bonus[provider_type], 0)
        # 17b-749-13(d)(1) takes the bonus from the payment that already holds
        # the supplement.
        return weekly_rate * (1 + supplement) * (1 + bonus)
