from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nd.dhs.ccap.rates.nd_ccap_age_group import (
    NDCCAPAgeGroup,
)
from policyengine_us.variables.gov.states.nd.dhs.ccap.rates.nd_ccap_provider_qris_step import (
    NDCCAPProviderQRISStep,
)
from policyengine_us.variables.gov.states.nd.dhs.ccap.rates.nd_ccap_provider_type import (
    NDCCAPProviderType,
)


class nd_ccap_infant_toddler_bonus(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "North Dakota CCAP infant/toddler bonus per child"
    definition_period = MONTH
    defined_for = "nd_ccap_eligible_child"
    reference = (
        "https://www.hhs.nd.gov/sites/default/files/documents/website-archive/human-services/2025-2027-ccdfstateplan-initial-archived.pdf#page=54",
        "https://www.hhs.nd.gov/ec-news/child-care-assistance-program-ccap-updates-2026",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.dhs.ccap.rates
        # The infant/toddler bonus is a separate provider payment, not capped
        # at the family's billed expenses or reduced by the co-payment.
        # HHS replaced the percentage-based bonus with flat amounts from
        # January 2026 (CCDF State Plan 4.3.3(a); HHS 2026 update).
        age_group = person("nd_ccap_age_group", period)
        bonus_amount = p.infant_toddler_bonus[age_group]
        if p.infant_toddler_bonus_rate:
            infant_or_toddler = (age_group == NDCCAPAgeGroup.INFANT) | (
                age_group == NDCCAPAgeGroup.TODDLER
            )
            state_max_rate = person("nd_ccap_state_max_rate", period)
            bonus_amount = (
                bonus_amount
                + state_max_rate * p.infant_toddler_bonus_rate * infant_or_toddler
            )
        qris_step = person("nd_ccap_provider_qris_step", period)
        step_2_or_higher = (
            (qris_step == NDCCAPProviderQRISStep.STEP_2)
            | (qris_step == NDCCAPProviderQRISStep.STEP_3)
            | (qris_step == NDCCAPProviderQRISStep.STEP_4)
        )
        # Approved relatives are not licensed providers and do not receive the
        # licensed-provider bonus.
        provider_type = person("nd_ccap_provider_type", period)
        is_licensed_provider = provider_type != NDCCAPProviderType.APPROVED_RELATIVE
        return bonus_amount * step_2_or_higher * is_licensed_provider
