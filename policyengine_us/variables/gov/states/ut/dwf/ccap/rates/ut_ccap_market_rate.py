from policyengine_us.model_api import *


class ut_ccap_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Utah CCAP monthly payment cap per child"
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

    def formula_2026_10_01(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.rates
        provider_type = person("ut_ccap_provider_type", period)
        age_group = person("ut_ccap_age_group", period)
        weekly_hours = person("childcare_hours_per_week", period.this_year)
        thresholds = p.participation_hours
        caps = p.participation_maximum[provider_type][age_group]
        part_time_cap = where(
            weekly_hours < thresholds.tier_2,
            caps["1"],
            where(weekly_hours < thresholds.tier_3, caps["2"], caps["3"]),
        )
        # Weekly care hours default to zero when the household has no hours input.
        return where(
            (weekly_hours > 0) & (weekly_hours < thresholds.tier_4),
            part_time_cap,
            p.market_rate[provider_type][age_group],
        )
