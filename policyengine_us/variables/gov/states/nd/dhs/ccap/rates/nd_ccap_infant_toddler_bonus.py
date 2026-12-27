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
from policyengine_us.variables.gov.states.nd.dhs.ccap.rates.nd_ccap_time_category import (
    NDCCAPTimeCategory,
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
        "https://ndlegis.gov/sites/default/files/resource/program-evaluation-document/27.9251.01000.pdf#page=26",
        "https://www.nd.gov/dhs/policymanuals/40028/Content/ML/2026/CCAP%20Release%2026.1%20Effective%20January.1.2026.pdf#page=1",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.dhs.ccap.rates
        # The infant/toddler bonus is a separate provider payment, not capped
        # at the family's billed expenses or reduced by the co-payment.
        provider_type = person("nd_ccap_provider_type", period)
        age_group = person("nd_ccap_age_group", period)
        # Licensed, tribally licensed and military licensed providers qualify.
        # The self-declared group holds self-declared and tribally registered
        # providers, which are not licensed. Neither are approved relatives.
        licensed = (provider_type == NDCCAPProviderType.CENTER) | (
            provider_type == NDCCAPProviderType.LICENSED_FAMILY
        )
        if p.infant_toddler_bonus_rate:
            infant_or_toddler = (age_group == NDCCAPAgeGroup.INFANT) | (
                age_group == NDCCAPAgeGroup.TODDLER
            )
            # The disability supplement and this bonus each use the base
            # provider rate (CCDF State Plan 4.3.3(a)). The plan requires a
            # Step 2 rating for that supplement but not for this bonus.
            time_category = person("nd_ccap_time_category", period)
            base_rate = where(
                time_category == NDCCAPTimeCategory.FULL_TIME,
                p.full_time[provider_type][age_group],
                p.part_time[provider_type][age_group],
            )
            return (
                base_rate * p.infant_toddler_bonus_rate * infant_or_toddler * licensed
            )
        # The flat amounts, from January 2026, need a Step 2 rating or higher.
        qris_step = person("nd_ccap_provider_qris_step", period)
        step_2_or_higher = (
            (qris_step == NDCCAPProviderQRISStep.STEP_2)
            | (qris_step == NDCCAPProviderQRISStep.STEP_3)
            | (qris_step == NDCCAPProviderQRISStep.STEP_4)
        )
        return p.infant_toddler_bonus[age_group] * step_2_or_higher * licensed
