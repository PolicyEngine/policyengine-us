from policyengine_us.model_api import *


class is_federal_medicaid_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person meets the federal Medicaid immigration status test"
    documentation = (
        "Whether a person's immigration status allows federally funded Medicaid: "
        "a citizen, a qualified noncitizen who is exempt from or past the "
        "five-year bar, a lawful resident under a Compact of Free "
        "Association, or a lawfully residing child or pregnant person in a "
        "state that takes the option in 42 U.S.C. 1396b(v)(4). The bar "
        "exemptions include qualified noncitizens with a military connection: "
        "veterans, active duty members and their spouses and dependent "
        "children (8 U.S.C. 1613(b)(2)), whose Medicaid eligibility 8 U.S.C. "
        "1612(b)(2)(C) also protects. That test uses "
        "is_snap_alien_military_connected, which implements the same "
        "exemption. Federal Medicaid law sets no ages for a dependent child, "
        "so the model borrows SNAP's (7 CFR 273.4(a)(6)(ii)(G)(3): under 18, "
        "a full-time student under 22, or disabled); that variable's "
        "documentation lists the proxies and their limits. "
        "State-funded coverage is left to "
        "is_medicaid_immigration_status_eligible. "
        "Because this variable is YEAR-defined, the status list dated "
        "2026-10-01 is read at January 1, so the 42 U.S.C. 1396b(v)(5) "
        "narrowing that starts October 1, 2026 applies to yearly Medicaid only "
        "from 2027. Medicare Savings Programs (QMB, SLMB and QI) and their "
        "premium calculations use the status list for each month. "
        "Medicare Savings Programs read years_since_us_entry as the years "
        "complete on January 1 and add the months since then, so enter a "
        "fraction (4.5 for an entry in July) to have the wait end inside "
        "the year. "
        "Medicare Savings Programs take a person's own yearly entry first, "
        "but from October 1, 2026 only for statuses that 42 U.S.C. "
        "1396b(v)(5) keeps, Compact residents among them, and under the "
        "lawfully residing option. "
        "The test also assumes every state covers qualified noncitizens "
        "who are exempt from or past the bar, though 8 U.S.C. 1612(b)(1) lets "
        "each state decide."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396b/#v",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-4-A",
        "https://uscode.house.gov/us/usc/t8/s1641/",
        "https://uscode.house.gov/us/usc/t8/s1612/#b-2-C",
        "https://uscode.house.gov/us/usc/t8/s1613/#b-2",
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title8-section1613&num=0&edition=prelim",
    )

    def formula(person, period, parameters):
        return federal_medicaid_immigration_status_eligible(person, period, parameters)


def _has_own_answer(person, name, year):
    """Who entered this yearly variable themselves, row by row.

    Once one person enters a calculated variable, Core stores false for
    everybody else in the calculation. Only the original rows show whose
    answer it is.
    """
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year):
        return np.zeros(person.count, dtype=bool)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people")
    if not rows:
        # An array supplies every row.
        return np.ones(person.count, dtype=bool)
    if person.count % len(rows):
        return np.zeros(person.count, dtype=bool)
    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )

    # Core stores a yearly entry from its first month on, so an answer dated July
    # belongs to the year that starts then.
    def answered(value):
        if isinstance(value, dict):
            return any(
                item is not None and to_period(str(key)).start == year.start
                for key, item in value.items()
            )
        return (
            value is not None
            and default is not None
            and to_period(default).start == year.start
        )

    # Axes repeat the original people in order.
    entered = [answered(row.get(name)) for row in rows.values()]
    return np.tile(entered, person.count // len(rows))


def federal_medicaid_immigration_status_eligible(person, period, parameters):
    """Apply the status list for the requested period to annual person data."""
    p = parameters(period).gov.hhs.medicaid.eligibility
    year = period.this_year
    immigration_status = person("immigration_status", year)
    immigration_status_str = immigration_status.decode_to_str()

    eligible_immigration_status = np.isin(
        immigration_status_str, p.eligible_immigration_statuses
    )
    citizen = immigration_status == immigration_status.possible_values.CITIZEN
    bar_exempt_status = np.isin(
        immigration_status_str, p.bar_exempt_immigration_statuses
    )
    years_since_entry = person("years_since_us_entry", year)
    if period.unit == MONTH:
        months_elapsed = period.start.month - 1
        years_since_entry = np.round(
            years_since_entry + months_elapsed / MONTHS_IN_YEAR, 4
        )
    past_five_year_bar = years_since_entry >= p.five_year_bar_years
    # 8 USC 1613(b)(2) exempts veterans, active duty members and their
    # spouses and dependent children from the five-year bar, the same
    # exemption SNAP applies.
    military_connected = person("is_snap_alien_military_connected", year)
    # 8 USC 1612(b)(2)(G) and 1613(b)(3) cover lawful residents under a
    # Compact of Free Association without the five-year bar.
    cofa_resident = p.covers_cofa_residents & (
        immigration_status == immigration_status.possible_values.COFA_RESIDENT
    )
    federally_eligible_status = (
        citizen
        | cofa_resident
        | (
            eligible_immigration_status
            & (bar_exempt_status | past_five_year_bar | military_connected)
        )
    )
    # 42 USC 1396b(v)(4) lets states cover lawfully residing children and
    # pregnant individuals without the qualified-alien limit or five-year bar.
    lawfully_residing_option_eligible = person(
        "is_medicaid_lawfully_residing_option_eligible", year
    )
    eligible = federally_eligible_status | lawfully_residing_option_eligible
    name = "is_federal_medicaid_immigration_status_eligible"
    own = _has_own_answer(person, name, year)
    if not own.any():
        return eligible
    answer = person(name, year)
    # From October 1, 2026, 42 U.S.C. 1396b(v)(5) pays only for the statuses on its
    # list, so an answer for the year carries no other status past that day. The
    # statute's list also has Compact residents.
    before = parameters("2026-09-30").gov.hhs.medicaid.eligibility
    if set(before.eligible_immigration_statuses) - set(p.eligible_immigration_statuses):
        compact = immigration_status == immigration_status.possible_values.COFA_RESIDENT
        answer = answer & (
            eligible_immigration_status | compact | lawfully_residing_option_eligible
        )
    return where(own, answer, eligible)


def yearly_federal_medicaid_immigration_status_eligible(person, year, parameters):
    """Keep each yearly answer as entered, including after September 2026."""
    name = "is_federal_medicaid_immigration_status_eligible"
    own = _has_own_answer(person, name, year)
    if own.all():
        return person(name, year)
    eligible = federal_medicaid_immigration_status_eligible(person, year, parameters)
    if not own.any():
        return eligible
    return where(own, person(name, year), eligible)
