from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.gov.states.va.dss.tanf.eligibility.va_tanf_child_immigration_eligible import (
    _exempt_status,
)
from policyengine_us.variables.gov.usda.snap.eligibility.waiting_period.is_snap_alien_military_connected import (
    military_connected,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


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
    served = person("is_veteran", year) | person("is_military", year)
    if year.start.year >= 2002:
        military = military_connected(person, year, parameters)
    else:
        filer_served = person.tax_unit.any(
            served & person("is_tax_unit_head_or_spouse", year)
        )
        military = person.marital_unit.any(served) | (
            person("is_tax_unit_dependent", year) & filer_served
        )
    # FSSA 2402.20.45 covers a veteran's child, whoever claims the child.
    for parent in co_resident_parent_indices(person, year):
        military = military | (
            person("is_child", year) & (parent >= 0) & served[parent]
        )
    # Core stores "no" for everybody else once one home enters the connection.
    entered = reported(person, "is_snap_alien_military_connected", year)
    if entered.any():
        entry = person("is_snap_alien_military_connected", year)
        military = where(entered, entry, military)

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
    # FSSA 2402.20.05 and 2402.20.15 keep refugees eligible for TANF after they
    # become permanent residents. 2402.20.05.05 lists exempt statuses for SNAP. A
    # year entered only for other homes reads as CITIZEN here.
    resident = status == statuses.LEGAL_PERMANENT_RESIDENT
    # Pub. L. 118-42, div. G, § 209(f)(3) removed the Medicaid-only
    # limit. Check coverage in the benefit month, not the year of entry.
    compact_covered = (
        "COFA_RESIDENT"
        in parameters(period).gov.dhs.immigration.qualified_noncitizen_status
    )
    simulation = person.simulation
    # Read each input directly. An enum entry in another home can mask
    # the conversion from the string input for the same year.
    for name in ("immigration_status", "immigration_status_str"):
        holder = simulation.get_holder(name)
        for prior in holder.get_input_periods(simulation.branch_name):
            if prior.start < year.start:
                earlier = person(name, prior)
                exempt |= resident & (
                    _exempt_status(earlier)
                    | (compact_covered & (earlier == statuses.COFA_RESIDENT))
                )
    return in_first_years & ~exempt


def nonrecipient(person, period):
    # Another person's entry fills blank rows with False. Replace a
    # decision only when that person supplied a new answer, including False.
    name = "in_tanf_is_nonrecipient"
    simulation = person.simulation
    months = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    result = np.zeros(person.count, dtype=bool)
    for month in sorted(months, key=lambda m: m.start):
        if month.start > period.start:
            break
        result = where(reported(person, name, month), person(name, month), result)
    return result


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
        return (
            eligible_status
            & ~on_ssi
            & ~nonrecipient(person, period)
            & ~five_year_barred(person, period, parameters)
        )
