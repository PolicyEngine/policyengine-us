from policyengine_us.model_api import *


class ut_ccap_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Utah CCAP maximum monthly payment per child"
    definition_period = MONTH
    defined_for = "ut_ccap_eligible_child"
    reference = (
        "https://jobs.utah.gov/occ/provider/table30824.pdf",
        "https://jobs.utah.gov/occ/provider/r986700.pdf#page=6",
        "https://jobs.utah.gov/Infosource/eligibilitymanual/Tables,_Appendicies,_and_Charts/Tables,_Appendicies,_and_Charts/Table_5_Monthly_Tiered_Participation_Maximum.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.rates
        provider_type = person("ut_ccap_provider_type", period)
        age_group = person("ut_ccap_age_group", period)
        return p.market_rate[provider_type][age_group]

    def formula_2024_10_01(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.rates
        provider_type = person("ut_ccap_provider_type", period)
        age_group = person("ut_ccap_age_group", period)
        market_rate = p.market_rate[provider_type][age_group]
        weekly_hours = person("ut_ccap_weekly_care_hours", period)
        thresholds = p.participation_hours
        caps = p.participation_maximum[provider_type][age_group]
        part_time_cap = select(
            [weekly_hours < thresholds.tier_2, weekly_hours < thresholds.tier_3],
            [caps["1"], caps["2"]],
            default=caps["3"],
        )
        part_time = (weekly_hours > 0) & (weekly_hours < thresholds.tier_4)
        return where(part_time, min_(market_rate, part_time_cap), market_rate)
