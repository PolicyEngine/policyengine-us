from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.is_in_snap_abawd_waived_area import (
    in_listed_abawd_waiver_area,
)
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.is_snap_abawd_countable_month import (
    counts_toward_time_limit,
)


def months_used_without_an_entry(person, year, parameters):
    """Countable months used before January where the law settles them, else -1.

    A month in which the time limit doesn't apply to a person never counts
    (7 CFR 273.24(b)(1)). So somebody outside the limit in January who comes
    under it later in the year has used none: P.L. 119-21 raised the age and
    ended exemptions, a child grew too old, or an area waiver ended. Where a
    waiver ended in the last three months of the year before, at most the
    months since then are used.

    Three exemptions in January settle nothing about the months before it:
    - An age that the limit still covered in October, by the ages in force
      then: through 52 from October 2023, through 54 from October 2024. So
      somebody who turned 53 or 55 in the next January can have used three.
    - One from work registration (7 U.S.C. 2015(o)(3)(D)), such as unemployment
      pay, comes and goes, unless a child at home exempted the person anyway.
    - Alaska's exemption window (7 U.S.C. 2015(o)(7)) opened after P.L. 119-21
      had covered most adults in it from August to October 2025.
    """
    january = year.first_month
    in_window = person("is_snap_abawd_in_good_faith_exemption_window", january)
    in_waived_area = person("is_in_snap_abawd_waived_area", january)

    def has_age_exemption(month, age):
        p = parameters(month).gov.usda.snap.work_requirements.abawd
        return p.age_threshold.exempted.calc(age) > 0

    # One age holds for the year, so in October the person was a year younger.
    age = person("age_in_month", january)
    october = january.offset(-3, "month")
    exempt_age = has_age_exemption(january, age)
    has_exempt_age = exempt_age & has_age_exemption(october, age - 1)
    # A child, veteran status and homelessness exempted the person then too.
    child_at_home = person("has_snap_abawd_household_child", january)
    only_age = exempt_age & ~(
        child_at_home
        | person("is_veteran", january)
        | person.household("is_homeless", january)
    )
    registration_exempt = person("is_snap_work_registration_exempt_non_age", january)
    unsettled = (
        (in_window | (registration_exempt & ~child_at_home) | only_age)
        & ~in_waived_area
        & ~has_exempt_age
    )
    is_subject = person("is_subject_to_snap_abawd", january)
    used = where(is_subject | unsettled, -1, 0)
    state_code = person.household("state_code_str", year)
    county = person.household("county_str", year)
    city = person.household("snap_abawd_waived_city", year).decode_to_str()
    # From October to December: the latest month with a waiver decides.
    for months_since in (2, 1, 0):
        month = january.offset(-1 - months_since, "month")
        # The lists of waived areas start in January 2018.
        listed = max(month.start, instant("2018-01-01"))
        abawd = parameters(listed).gov.usda.snap.work_requirements.abawd
        was_waived = in_listed_abawd_waiver_area(abawd, state_code, county, city)
        used = where(was_waived & (used != 0), months_since, used)
    return used


def has_countable_months_left(person, period, parameters):
    """Whether the person has countable months left. False if that isn't known."""

    def abawd(month):
        return parameters(month).gov.usda.snap.work_requirements.abawd

    if abawd(period).time_limit_suspended:
        return False
    year = period.this_year
    months = year.get_subperiods(MONTH)[: period.start.month - 1]
    suspended = [
        index for index, month in enumerate(months) if abawd(month).time_limit_suspended
    ]
    name = "snap_abawd_countable_months_used"
    if suspended:
        # Section 2301(b): months through the end of the suspension don't count.
        months = months[suspended[-1] + 1 :]
        known = np.ones(person.count, dtype=bool)
        used = np.zeros(person.count)
    else:
        used = months_used_without_an_entry(person, year, parameters)
        if has_input_for_period(person.simulation, name, year):
            entry = person(name, year)
            used = where(entry >= 0, entry, used)
        known = used >= 0
        used = max_(used, 0)
    # 7 CFR 273.24(b)(3): when a State's own 36-month period starts, nobody
    # there has used a month of it, whatever the count before.
    state_code = person.household("state_code_str", year)
    starts = [
        np.isin(state_code, abawd(month).fixed_period_start_states)
        for month in [*months, period]
    ]
    if not (known.any() or np.any(starts)):
        return False
    name = "is_snap_abawd_countable_month"
    # From January upward: each month then finds the earlier ones stored.
    for month, start in zip(months, starts):
        counted = person(name, month)
        if has_input_for_period(person.simulation, name, month):
            # Somebody else's entry leaves a false here. Work the month out.
            own = counts_toward_time_limit(person, month, parameters)
            counted = where(reported(person, name, month), counted, own)
        used = where(start, 0, used) + counted
        known = known | start
    known = known | starts[-1]
    used = where(starts[-1], 0, used)
    return known & (used < abawd(period).countable_month_limit)


def calculated_abawd_work_requirements(person, period, parameters):
    p = parameters(period).gov.usda.snap.work_requirements.abawd
    is_working = person("is_fulfilling_snap_abawd_work_requirement", period)
    is_exempt = person("is_snap_abawd_exempt", period)
    # Public Law 116-127, section 2301(a): from April 2020 through June
    # 2023, eligibility is not limited under 7 U.S.C. 2015(o)(2) unless
    # the person does not comply with a work program or workfare
    # program the State agency offered.
    is_suspended = p.time_limit_suspended & ~person(
        "is_snap_abawd_offered_program_noncompliant", period
    )
    months_left = has_countable_months_left(person, period, parameters)
    return is_working | is_exempt | is_suspended | months_left


class meets_snap_abawd_work_requirements(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for SNAP benefits via Able-Bodied Adult Without Dependents (ABAWD) work requirements"
    definition_period = MONTH
    documentation = (
        "Whether the person meets the Able-Bodied Adult Without Dependents "
        "(ABAWD) work requirements or is exempt from them. Under "
        "7 CFR 273.24(b), snap_abawd_countable_months_used gives the count "
        "before January in the State's 36-month period. The model adds "
        "countable months of SNAP receipt earlier in the year. A blank or "
        "-1 assumes all three months are used, except for somebody whom the "
        "limit didn't cover in January or whose area waiver ended in the "
        "three months before (see snap_abawd_countable_months_used). In July "
        "2023 the count "
        "starts at zero for everyone under P.L. 116-127, section 2301(b), "
        "and it starts at zero again when a State's own 36-month period "
        "starts (fixed_period_start_states). "
        "The work test compares average weekly hours "
        "(worked plus work program) times 52 / 12 with 80 hours a month, the "
        "7 CFR 273.24(a)(1)(i) definition of 20 hours a week averaged "
        "monthly; hours worked are averaged over the year, so the result "
        "applies to every month (see snap_work_requirement_weekly_hours), "
        "except that when SNAP counts wages by month, weeks worked are "
        "divided among the paid months in proportion to wages, up to usual "
        "weekly hours."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.24",
        "https://www.congress.gov/119/plaws/publ21/PLAW-119publ21.pdf#page=11",
        # PDF pages 11-12
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=11",
    )

    def formula(person, period, parameters):
        return calculated_abawd_work_requirements(person, period, parameters)
