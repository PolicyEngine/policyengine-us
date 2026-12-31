from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.is_in_snap_abawd_waived_area import (
    in_listed_abawd_waiver_area,
)


def months_used_without_an_entry(person, year, parameters):
    """Countable months used before January where the law settles them, else -1.

    A month in which the time limit doesn't apply to a person never counts
    (7 CFR 273.24(b)(1)). None are used where one of these kept the person
    outside the limit in January and so in the autumn before too:
    - An area waiver.
    - An age outside the limit by the ages in force in January and in October.
      Somebody who turned 53 in January 2024 or 55 in January 2025 was inside
      it in October and can have used three.
    - A child in the household. Alaska's exemption window (7 U.S.C. 2015(o)(7))
      opened after P.L. 119-21 had covered most adults in it from August to
      October 2025, so a child settles nothing there.
    - Veteran status or former foster care, until P.L. 119-21.
    Any other exemption in January can be new, such as unemployment pay or
    homelessness. Where a waiver ended in the last three months of the year
    before, at most the months since then are used.
    """
    january = year.first_month
    october = january.offset(-3, "month")

    def abawd(month):
        return parameters(month).gov.usda.snap.work_requirements.abawd

    def has_age_exemption(month, age):
        return abawd(month).age_threshold.exempted.calc(age) > 0

    age = person("age_in_month", january)
    # The yearly age is the one after this year's birthday.
    has_exempt_age = has_age_exemption(january, age) & has_age_exemption(
        october, person("age", year) - 1
    )
    has_child = person("has_snap_abawd_household_child", january) & ~person(
        "is_snap_abawd_in_good_faith_exemption_window", january
    )
    foster_care_age = abawd("2025-06-01").age_threshold.former_foster_care
    former_foster_youth = person("was_in_foster_care", january) & (
        age <= foster_care_age
    )
    fra_exempt = (
        abawd(january).fra_exemptions_apply
        & ~person("is_snap_abawd_hr1_in_effect", january)
        & (person("is_veteran", january) | former_foster_youth)
    )
    in_waived_area = person("is_in_snap_abawd_waived_area", january)
    used = where(in_waived_area | has_exempt_age | has_child | fra_exempt, 0, -1)
    state_code = person.household("state_code_str", year)
    county = person.household("county_str", year)
    # From October to December: the latest month with a waiver decides.
    for months_since in (2, 1, 0):
        month = january.offset(-1 - months_since, "month")
        # The lists of waived areas start in January 2018.
        listed = max(month.start, instant("2018-01-01"))
        was_waived = in_listed_abawd_waiver_area(abawd(listed), state_code, county)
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
    if not known.any():
        return False
    # From January upward: each month then finds the earlier ones stored.
    for month in months:
        used = used + person("is_snap_abawd_countable_month", month)
    return known & (used < abawd(period).countable_month_limit)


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
        "limit left out in January and in the autumn before, or whose area "
        "waiver ended in the three months before (see "
        "snap_abawd_countable_months_used). In July 2023 the count "
        "starts at zero for everyone under P.L. 116-127, section 2301(b). "
        "The work test compares average weekly hours "
        "(worked plus work program) times 52 / 12 with 80 hours a month, the "
        "7 CFR 273.24(a)(1)(i) definition of 20 hours a week averaged "
        "monthly; hours worked are averaged over the year, so the result "
        "applies to every month (see snap_work_requirement_weekly_hours)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.24",
        "https://www.congress.gov/119/plaws/publ21/PLAW-119publ21.pdf#page=11",
        # PDF pages 11-12
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=11",
    )

    def formula(person, period, parameters):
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
