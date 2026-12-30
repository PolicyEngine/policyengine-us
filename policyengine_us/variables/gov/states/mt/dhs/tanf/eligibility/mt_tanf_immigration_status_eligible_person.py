from policyengine_us.model_api import *


def _anniversary(start, years):
    # Retain the day offset. February 29 rolls to March 1 in a non-leap year.
    month = start.astype("datetime64[M]")
    return month + np.timedelta64(int(years), "Y") + (start - month)


def _reported_duration(person, year):
    # Core tracks whole input arrays. In a household situation, distinguish
    # an explicit five years from a missing person's default in that array.
    name = "years_since_us_entry"
    simulation = person.simulation
    if not has_input_for_period(simulation, name, year):
        return False
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = situation.get("people") if isinstance(situation, dict) else None
    if not people:
        return True
    reported = []
    for inputs in people.values():
        value = inputs.get(name)
        if isinstance(value, dict):
            value = value.get(str(year), value.get(year.start.year))
        reported.append(value is not None)
    return np.tile(reported, person.count // len(people))


class mt_tanf_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Montana TANF based on immigration status"
    definition_period = MONTH
    reference = (
        # PDF pages 1-3
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title8/pdf/USCODE-2024-title8-chap14-subchapI-sec1613.pdf#page=1",  # 8 U.S.C. § 1613(a)–(b)
        "https://www.govinfo.gov/content/pkg/FR-1997-11-17/pdf/97-29851.pdf#page=72",  # 62 FR 61415
        # PDF pages 4-5, 8-11
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF301.2.pdf#page=4",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        gov = parameters(period).gov
        p = gov.states.mt.dhs.tanf
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        status_name = status.decode_to_str()
        qualified_status = np.isin(status_name, p.qualified_noncitizen_status)
        subject_to_bar = np.isin(status_name, p.five_year_bar_statuses)
        individual_exemption = person(
            "mt_tanf_immigration_exempt_from_five_year_bar", period
        )

        assessment_date = person("mt_tanf_immigration_screen_date", period)
        first_day = np.datetime64(period.start.date)
        assessment_date = where(
            assessment_date.astype("datetime64[M]")
            == first_day.astype("datetime64[M]"),
            assessment_date,
            first_day,
        )
        entry = person("mt_tanf_us_entry_date", year)
        qualified = person("mt_tanf_qualified_status_date", year)
        continuous_presence = person(
            "mt_tanf_continuous_presence_until_qualified", year
        )
        cutoff = np.datetime64("1996-08-22")  # 8 U.S.C. § 1613(a)
        grandfathered = (entry < cutoff) & ((qualified < cutoff) | continuous_presence)

        # Use the later known date, or the only known date if one is missing.
        missing = np.datetime64(date.max)
        start = where(
            (entry != missing) & (qualified != missing),
            np.maximum(entry, qualified),
            np.minimum(entry, qualified),
        )
        status_started = (start == missing) | (assessment_date >= start)
        # When qualification is unknown, the reported duration and time
        # since a known entry must both cover the wait.
        duration = person("years_since_us_entry", year)
        wait = gov.hhs.tanf.five_year_bar_years
        past_bar = (
            (start == missing) | (assessment_date >= _anniversary(start, wait))
        ) & ((qualified != missing) | (duration >= wait))
        has_quarters = (
            person("mt_tanf_qualifying_quarters", period)
            >= p.qualifying_quarters_threshold
        )
        # TANF 301-2 p. 5 gives pre-cutoff permanent residents a separate basis.
        meets_requirements = (
            grandfathered & (status == statuses.LEGAL_PERMANENT_RESIDENT)
        ) | ((grandfathered | past_bar) & has_quarters)

        # The remaining listed statuses expire the first month beginning
        # on or after the seventh anniversary of admission or designation.
        limit = p.refugee_eligibility_years
        # A designation can follow arrival. Without its date, a shorter
        # reported duration can still establish a current window. Refugees
        # enter as refugees, so a known admission date controls.
        designation = (status != statuses.REFUGEE) & (qualified == missing)
        use_duration = designation & _reported_duration(person, year)
        within_limit = where(
            start != missing,
            (first_day < _anniversary(start, limit))
            | (use_duration & (duration < limit)),
            duration < limit,
        )
        eligible = qualified_status & where(
            subject_to_bar, meets_requirements, within_limit
        )
        # Public Law 118-42, div. G, section 209(f)(2). No wait or quarters.
        cofa = (status == statuses.COFA_RESIDENT) & (
            assessment_date >= np.datetime64("2024-03-09")
        )
        # An independent basis may predate a later adjustment, but never entry.
        entered = (entry == missing) | (assessment_date >= entry)
        return (
            (status == statuses.CITIZEN)
            | (entered & individual_exemption)
            | (status_started & (cofa | eligible))
        )
