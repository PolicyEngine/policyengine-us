from policyengine_us.model_api import *


class nc_tanf_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets the North Carolina Work First citizenship or immigration status requirement"
    documentation = (
        "A citizen, or a qualified immigrant who is exempt from the five-year "
        "exclusion or has held the status for five years. years_since_us_entry "
        "holds the years in qualified status for the whole calendar year. "
        "Without an entry the five years are over. Enter a permanent resident "
        "who first came as a refugee, asylee or with deportation withheld with "
        "that first status, because that person doesn't wait (WF-111 page 15). "
        "A resident under a Compact of Free Association qualifies from March 9, "
        "2024 and counts for all of 2024."
    )
    definition_period = YEAR
    defined_for = StateCode.NC
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/wf111.pdf#page=1",
        "https://policies.ncdhhs.gov/wp-content/uploads/wf111.pdf#page=14",
        "https://uscode.house.gov/us/usc/t8/s1613/",
        "https://www.govinfo.gov/content/pkg/PLAW-118publ42/html/PLAW-118publ42.htm",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.hhs.tanf
        status = person("immigration_status", period)
        statuses = status.possible_values
        compact = status == statuses.COFA_RESIDENT
        no_wait = (
            (status == statuses.CITIZEN)
            | np.isin(status.decode_to_str(), p.bar_exempt_immigration_statuses)
            | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
            | compact
            | person("is_snap_alien_military_connected", period)
            | (person("years_since_us_entry", period) >= p.five_year_bar_years)
        )
        # Pub. L. 118-42, div. G, section 209(f) lets Compact residents qualify
        # from March 9, 2024. Work First is worked out for the year, so the list
        # at the end of the year decides for this status.
        december = period.get_subperiods(MONTH)[-1]
        year_end = parameters(december).gov.dhs.immigration.qualified_noncitizen_status
        compact_qualifies = compact & np.isin("COFA_RESIDENT", year_end)
        qualified = person("is_citizen_or_legal_immigrant", period)
        return (qualified & no_wait) | compact_qualifies
