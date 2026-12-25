from policyengine_us.model_api import *


def _status_and_exception(person, period, parameters):
    """Whether each person has a qualified status, and an exception.

    The military and residence exceptions use the federal status list separately.
    """
    p = parameters(period).gov.ssa.ssi
    p_status = p.eligibility.status
    status = person("immigration_status", period)
    status_str = status.decode_to_str()
    permanent_resident = status == status.possible_values.LEGAL_PERMANENT_RESIDENT

    # 8 USC 1612(a)(2)(B): permanent residents with 40 work quarters.
    has_quarters = (
        person("ssi_qualifying_quarters_earnings", period)
        >= p.income.sources.qualifying_quarters_threshold
    )

    # 8 USC 1612(a)(2)(A): until seven years after admission or grant,
    # whatever the present status.
    within_time_limit = (
        person("years_since_us_entry", period) < p_status.time_limited_exception.years
    )
    time_limited = np.isin(status_str, p_status.time_limited_exception.statuses)
    from_time_limited = person("is_ssi_lpr_in_time_limited_category", period)

    meets_exception = select(
        [permanent_resident, time_limited],
        [
            has_quarters | (from_time_limited & within_time_limit),
            within_time_limit,
        ],
        default=not p_status.exception_required,
    )
    qualified = np.isin(status_str, p_status.qualified_noncitizen_status)
    return qualified, meets_exception


class is_ssi_qualified_noncitizen(Variable):
    value_type = bool
    entity = Person
    label = "Is an SSI qualified noncitizen"
    documentation = (
        "Whether a noncitizen meets one of SSI's exceptions: a permanent "
        "resident with 40 work quarters; a refugee, asylee, person whose "
        "deportation is withheld, or Cuban or Haitian entrant within seven "
        "years of the admission or grant, including one who is now a "
        "permanent resident; a qualified noncitizen with a military "
        "connection; or a blind or disabled qualified noncitizen who lived "
        "lawfully in the US on August 22, 1996. Residence is estimated from "
        "years_since_us_entry and assumed for conditional entrants. "
        "The military test is the one SNAP and Medicaid use "
        "(is_snap_alien_military_connected). years_since_us_entry holds one "
        "number for the whole year, so a person whose seven years end during "
        "the year keeps or loses every month of it. Not modeled: the "
        "exceptions for people who received SSI on August 22, "
        "1996, and for American Indians born abroad, trafficking victims "
        "treated as refugees, and the special laws that treat some Afghan "
        "and Ukrainian parolees like refugees."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/8/1612#a",
        "https://uscode.house.gov/us/usc/t8/s1612/#a-2-F",
        "https://uscode.house.gov/us/usc/t8/s1641/#c",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502100",
    )

    def formula(person, period, parameters):
        qualified, meets_exception = _status_and_exception(person, period, parameters)
        return qualified & meets_exception

    def formula_1997(person, period, parameters):
        qualified, meets_exception = _status_and_exception(person, period, parameters)
        # The military exception in 8 USC 1612(a)(2)(C) uses the federal
        # definition, including qualified battered noncitizens under 1641(c).
        federal_statuses = parameters(
            period
        ).gov.dhs.immigration.qualified_noncitizen_status
        status = person("immigration_status", period).decode_to_str()
        federally_qualified = np.isin(status, federal_statuses)
        military = person("is_snap_alien_military_connected", period)
        # 8 USC 1612(a)(2)(F)(i). Compare elapsed years to avoid losing
        # precision by subtracting a float32 duration from a calendar year.
        cutoff = parameters(period).gov.ssa.ssi.eligibility.status.residence_cutoff
        years = person("years_since_us_entry", period)
        # Conditional entry under 8 USC 1641(b)(6) predates April 1980.
        resident = (years >= np.float32(period.start.year - cutoff)) | (
            status == "CONDITIONAL_ENTRANT"
        )
        blind_or_disabled = person("is_blind", period) | person(
            "is_ssi_disabled", period
        )
        return (qualified & meets_exception) | (
            federally_qualified & (military | (resident & blind_or_disabled))
        )
