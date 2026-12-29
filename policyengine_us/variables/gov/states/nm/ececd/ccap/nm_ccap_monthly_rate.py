from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.ececd.ccap.nm_ccap_provider_type import (
    NMCCAPProviderType,
)
from policyengine_us.variables.gov.states.nm.ececd.ccap.nm_ccap_age_group import (
    NMCCAPAgeGroup,
)
from policyengine_us.variables.gov.states.nm.ececd.ccap.nm_ccap_placement_type import (
    NMCCAPPlacementType,
)
from policyengine_us.variables.gov.states.nm.ececd.ccap.nm_ccap_service_unit import (
    NMCCAPServiceUnit,
)


def provider_rate(rates, provider_type, focus_level, age_group):
    # Licensed Center / Group Home / Family Home rates vary by FOCUS level
    # and age group; Registered / In-Home receives a single rate by age
    # group with no FOCUS dimension.
    types = NMCCAPProviderType
    registered_rate = rates.registered_home[age_group]
    return select(
        [
            provider_type == types.CENTER,
            provider_type == types.GROUP_HOME,
            provider_type == types.FAMILY_HOME,
            provider_type == types.REGISTERED_HOME,
        ],
        [
            rates.center[focus_level][age_group],
            rates.group_home[focus_level][age_group],
            rates.family_home[focus_level][age_group],
            registered_rate,
        ],
        default=registered_rate,
    )


class nm_ccap_monthly_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "New Mexico CCAP monthly provider reimbursement rate"
    defined_for = "nm_ccap_eligible_child"
    reference = (
        "https://www.nmececd.org/wp-content/uploads/2024/05/Cost-Model-Reimbursement-Rate-Flyer-English-and-Spanish-Revised-May-2024.pdf#page=2",
        "https://www.nmececd.org/wp-content/uploads/2025/11/8.9.3_integrated_FULL-TEXT.pdf#page=16",
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/b0e207a9-a1a3-412d-9660-0a6e925f6f25/8.9.3.pdf#page=18",
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/b0e207a9-a1a3-412d-9660-0a6e925f6f25/8.9.3.pdf#page=20",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.ececd.ccap
        provider_type = person("nm_ccap_provider_type", period)
        focus_level = person("nm_ccap_focus_level", period)
        age_group = person("nm_ccap_age_group", period)
        service_unit = person("nm_ccap_service_unit", period)

        rates = p.rates
        child = (provider_type, focus_level, age_group)
        full_time_rate = provider_rate(rates, *child)
        # Part-time service units pay a fraction of the full-time rate.
        applicable_rate = full_time_rate * rates.service_unit_fraction[service_unit]
        # The model backfills the first published amounts into earlier months.
        # Use the schedule's effective date to preserve the earlier fractions.
        placement = person("nm_ccap_placement_type", period)
        if rates.published_part_time_rates:
            types = NMCCAPProviderType
            hours = person("childcare_hours_per_week", period.this_year)
            below_full_time = service_unit != NMCCAPServiceUnit.FULL_TIME
            preschool = age_group == NMCCAPAgeGroup.PRESCHOOL
            infant_or_toddler = (age_group == NMCCAPAgeGroup.INFANT) | (
                age_group == NMCCAPAgeGroup.TODDLER
            )
            # The state calls care by two providers part time.
            two_providers = service_unit == NMCCAPServiceUnit.PART_TIME_2
            enough_hours = hours >= rates.service_unit.wrap_around_hours
            # Without a stated placement, Head Start shows wrap-around care.
            wrap_around = (
                preschool
                & person("is_enrolled_in_head_start", period.this_year)
                & enough_hours
                & below_full_time
                & ~two_providers
            )
            # Otherwise the part-time rate applies only where it is nearer to
            # the rule than the fraction even if the care is wrap-around care.
            # Wrap-around rates are 60% of full time for infants, toddlers and
            # preschool children in registered homes, and about 75% for
            # preschool children in centers and group homes and for children of
            # school age, who keep the fraction.
            low_wrap_around = infant_or_toddler | (
                preschool & (provider_type == types.REGISTERED_HOME)
            )
            part_time = below_full_time & (
                two_providers
                | (preschool & (provider_type == types.FAMILY_HOME))
                | ((hours > 0) & (low_wrap_around | ~enough_hours))
            )
            not_stated = placement == NMCCAPPlacementType.NOT_STATED
            applicable_rate = select(
                [
                    (placement == NMCCAPPlacementType.WRAP_AROUND)
                    | (not_stated & wrap_around),
                    (placement == NMCCAPPlacementType.PART_TIME)
                    | (not_stated & part_time),
                ],
                [
                    provider_rate(rates.wrap_around, *child),
                    provider_rate(rates.part_time, *child),
                ],
                default=applicable_rate,
            )
        applicable_rate = where(
            placement == NMCCAPPlacementType.NO_PLACEMENT, 0, applicable_rate
        )
        # Non-traditional-hours differential adds a share of the applicable rate.
        non_traditional_hours = person("nm_ccap_non_traditional_hours", period)
        supplement_rate = p.supplements.non_traditional_hours.calc(
            non_traditional_hours
        )
        return applicable_rate * (1 + supplement_rate)
