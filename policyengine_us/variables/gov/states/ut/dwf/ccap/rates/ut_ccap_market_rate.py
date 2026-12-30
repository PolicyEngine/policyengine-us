from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ut.dwf.ccap.eligibility.ut_ccap_activity_eligible import (
    _annual_pay,
    _qualifying_work_hours,
)
from policyengine_us.variables.gov.states.ut.dwf.ccap.rates.ut_ccap_age_group import (
    UTCCAPAgeGroup,
)


def _has_business_work(person, period):
    # Manual 330-3 does not specify how to average business hours for
    # the income estimate. Leave these clients out pending manual 426-8.
    year = period.this_year
    business = (
        (_annual_pay(person, year, "self_employment_income") != 0)
        | (_annual_pay(person, year, "sstb_self_employment_income") != 0)
        | (person("partnership_self_employment_net_earnings", year) != 0)
        | (person("farm_operations_income", year) != 0)
        | (person("ut_ccap_weekly_self_employment_hours", year) > 0)
    )
    for offset in (1, 2, 3):
        month = period.offset(-offset)
        business = business | (person("ut_ccap_self_employment_hours", month) > 0)
    return business


def _approved_hours(person, period, parameters, care_hours):
    # Manual 330-3 compares declared need with average work hours. A
    # nonclient or a parent unable to provide care cannot limit the other
    # parent's hours. If all clients are disabled, use the working client.
    unit = person.spm_unit
    year = period.this_year
    client = person("ut_ccap_is_client", year)
    able = client & ~person("is_disabled", year)
    work = _qualifying_work_hours(person, period, parameters)
    employee = client & ~_has_business_work(person, period) & (work > 0)
    # Spouses share the need for care. Adults who aren't married to each
    # other may each have their own children. The inputs used here don't
    # say whose child it is, so take the longer job across marital units.
    # This covers at least the hours worked by the client caring for that child.
    couple = person.marital_unit
    within = where(
        couple.any(able),
        couple.min(where(able & employee, work, np.inf)),
        couple.max(where(employee, work, 0)),
    )
    limit = unit.max(within)
    # Training hours and previously certified need are unavailable.
    student = person("is_full_time_student", year) | person(
        "is_part_time_college_student", year
    )
    keep_schedule = unit("meets_ccdf_activity_test", year) | unit.any(client & student)
    if period.start >= (2026, 8, 1):
        keep_schedule |= unit("ut_ccap_enrolled", period) & ~unit(
            "ut_ccap_at_redetermination", period
        )
    apply_limit = (care_hours > 0) & (limit > 0) & ~keep_schedule
    return where(apply_limit, min_(care_hours, limit), care_hours)


class ut_ccap_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Utah CCAP monthly payment cap per child"
    definition_period = MONTH
    defined_for = "ut_ccap_eligible_child"
    reference = (
        "https://jobs.utah.gov/Infosource/eligibilitymanual/300_Participation_Requirements/330-3_Determining_Need_for_Child_Care.htm",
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

        hours = person("ut_ccap_weekly_care_hours", period)
        if period.start >= (2025, 11, 1):
            hours = _approved_hours(person, period, parameters, hours)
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
