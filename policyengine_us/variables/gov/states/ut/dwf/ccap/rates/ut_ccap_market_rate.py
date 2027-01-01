from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ut.dwf.ccap.eligibility.ut_ccap_weekly_care_hours import (
    own_care_hours,
)
from policyengine_us.variables.gov.states.ut.dwf.ccap.rates.ut_ccap_age_group import (
    UTCCAPAgeGroup,
)


class ut_ccap_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Utah CCAP monthly payment cap per child"
    definition_period = MONTH
    defined_for = "ut_ccap_eligible_child"
    reference = (
        "https://jobs.utah.gov/occ/provider/table30824.pdf",
        "https://jobs.utah.gov/occ/provider/r986700.pdf#page=2",
        "https://jobs.utah.gov/occ/provider/r986700.pdf#page=6",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/Tables,_Appendicies,_and_Charts/Tables,_Appendicies,_and_Charts/Table_5_Monthly_Tiered_Participation_Maximum.htm",
        "https://jobs.utah.gov/occ/ccdfplan.pdf#page=62",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.rates
        provider_type = person("ut_ccap_provider_type", period)
        age_group = person("ut_ccap_age_group", period)
        rates = p.market_rate[provider_type]
        approved = person("ut_ccap_special_needs_approved", period)
        # Approved care for children ages two and older uses the infant cap
        # for the same provider tier.
        use_infant_rate = approved & (age_group != UTCCAPAgeGroup.UNDER_TWO)
        return where(use_infant_rate, rates.UNDER_TWO, rates[age_group])

    def formula_2024_10_01(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.rates
        provider_type = person("ut_ccap_provider_type", period)
        age_group = person("ut_ccap_age_group", period)
        special_needs = person("ut_ccap_special_needs_approved", period)

        hours = own_care_hours(person, period)
        thresholds = p.participation_hours
        tier = select(
            [hours < thresholds.tier_2, hours < thresholds.tier_3],
            ["1", "2"],
            default="3",
        )
        standard_cap = p.participation_maximum[provider_type][age_group][tier]
        standard_market_rate = p.market_rate[provider_type][age_group]

        special_needs_age = where(
            age_group == age_group.possible_values.UNDER_TWO,
            "under_two",
            "two_or_older",
        )
        special_needs_rates = p.special_needs_maximum[provider_type][special_needs_age]
        market_rate = where(
            special_needs, special_needs_rates["4"], standard_market_rate
        )
        part_time_cap = where(special_needs, special_needs_rates[tier], standard_cap)
        full_time = (hours == 0) | (hours >= thresholds.tier_4)
        return where(full_time, market_rate, min_(part_time_cap, market_rate))
