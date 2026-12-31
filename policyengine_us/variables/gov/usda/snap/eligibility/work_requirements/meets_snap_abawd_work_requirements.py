from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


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
    elif has_input_for_period(person.simulation, name, year):
        entry = person(name, year)
        known = entry >= 0
        used = where(known, entry, 0)
    else:
        known = np.zeros(person.count, dtype=bool)
        used = np.zeros(person.count)
    # 7 CFR 273.24(b)(3): when a State's own 36-month period starts, nobody
    # there has used a month of it, whatever the count before.
    state_code = person.household("state_code_str", year)
    starts = [
        np.isin(state_code, abawd(month).fixed_period_start_states)
        for month in [*months, period]
    ]
    if not (known.any() or np.any(starts)):
        return False
    # From January upward: each month then finds the earlier ones stored.
    for month, start in zip(months, starts):
        used = where(start, 0, used) + person("is_snap_abawd_countable_month", month)
        known = known | start
    known = known | starts[-1]
    used = where(starts[-1], 0, used)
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
        "-1 assumes all three months are used. In July 2023 the count "
        "starts at zero for everyone under P.L. 116-127, section 2301(b), "
        "and it starts at zero again when a State's own 36-month period "
        "starts (fixed_period_start_states). "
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
