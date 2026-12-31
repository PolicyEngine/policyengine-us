from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.decal.caps.payment.ga_caps_provider_type import (
    GACAPSProviderType,
)


class ga_caps_maximum_weekly_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Georgia CAPS maximum weekly benefit per child"
    definition_period = MONTH
    # The rate is defined for every child of CAPS age, so a sibling CAPS can't
    # cover for immigration status still weighs in the split of an undivided
    # bill. ga_caps pays only for covered children.
    defined_for = "ga_caps_age_eligible_child"
    reference = (
        "https://caps.decal.ga.gov/assets/downloads/CAPS/AppendixC-CAPS%20Reimbursement%20Rates.pdf#page=1",
        "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=58",
    )

    def formula(person, period, parameters):
        p_caps = parameters(period).gov.states.ga.decal.caps
        p = p_caps.rates
        zone = person.household("ga_caps_zone", period)
        age_group = person("ga_caps_age_group", period)
        care_type = person("ga_caps_care_type", period)
        provider_type = person("ga_caps_provider_type", period)

        # Manual 10.6: a part-time scholarship covers one or two days of care in a
        # service week; "If care is needed for more than 2 days in a service week,
        # then a full time scholarship must be authorized."
        days_per_week = person("childcare_days_per_week", period.this_year)
        is_part_time = (care_type == care_type.possible_values.PART_TIME) & (
            days_per_week <= p_caps.part_time.max_days
        )
        full_time_by_days = (care_type == care_type.possible_values.PART_TIME) & (
            ~is_part_time
        )
        rate_care_type = where(
            full_time_by_days,
            care_type.possible_values.FULL_TIME.name,
            care_type.decode_to_str(),
        )

        center_rate = p.center[zone][age_group][rate_care_type]
        family_rate = p.family[zone][age_group][rate_care_type]
        informal_rate = p.informal[zone][age_group][rate_care_type]

        rate = select(
            [
                provider_type == GACAPSProviderType.CENTER,
                provider_type == GACAPSProviderType.FAMILY,
                provider_type == GACAPSProviderType.INFORMAL,
            ],
            [center_rate, family_rate, informal_rate],
            default=center_rate,
        )

        # Per Appendix C, part-time rates are per-day while full-time and
        # before/after-school rates are per-week, so only part-time is scaled
        # by days. A part-time child with childcare_days_per_week unset (0)
        # yields $0 here by design — the household must supply days per week
        # for a part-time rate to apply.
        return where(is_part_time, rate * days_per_week, rate)
