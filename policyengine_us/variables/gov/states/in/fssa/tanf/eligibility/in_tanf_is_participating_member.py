from policyengine_us.model_api import *


def five_year_barred(person, period, parameters):
    # Indiana's grant schedule starts in October 1997.
    if period.start < (1997, 10, 1):
        return np.zeros(person.count, dtype=bool)
    p = parameters(period).gov.hhs.tanf
    year = period.this_year
    in_first_years = person("years_since_us_entry", year) < p.five_year_bar_years
    if not in_first_years.any():
        return in_first_years

    # The SNAP age thresholds first apply on January 20, 2001. Before
    # the first full year, use the statutory family connection as in AR TEA.
    if year.start.year >= 2002 or has_input_for_period(
        person.simulation, "is_snap_alien_military_connected", year
    ):
        military = person("is_snap_alien_military_connected", year)
    else:
        served = person("is_veteran", year) | person("is_military", year)
        filer_served = person.tax_unit.any(
            served & person("is_tax_unit_head_or_spouse", year)
        )
        military = person.marital_unit.any(served) | (
            person("is_tax_unit_dependent", year) & filer_served
        )

    # 8 USC 1613(b)(3) and 22 USC 7105 also cover Compact residents
    # and trafficking survivors outside the federal TANF parameter list.
    status = person("immigration_status", year)
    statuses = status.possible_values
    exempt = (
        np.isin(status.decode_to_str(), p.bar_exempt_immigration_statuses)
        | (status == statuses.CITIZEN)
        | (status == statuses.COFA_RESIDENT)
        | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
        | military
    )
    return in_first_years & ~exempt


class in_tanf_is_participating_member(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Participates in the Indiana TANF grant"
    defined_for = StateCode.IN
    # FSSA 3215.05.15 and 3215.05.20, PDF pages 22-23
    reference = (
        "https://www.in.gov/fssa/dfr/files/3200.pdf#page=22",
        "https://uscode.house.gov/us/usc/t8/s1613/",
    )

    def formula(person, period, parameters):
        eligible_status = person("is_citizen_or_legal_immigrant", period.this_year)
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        return eligible_status & ~on_ssi & ~five_year_barred(person, period, parameters)
