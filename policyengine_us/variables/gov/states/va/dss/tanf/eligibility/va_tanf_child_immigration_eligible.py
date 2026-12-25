from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


class va_tanf_child_immigration_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF immigration requirements for a child"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Uses annual immigration status and years since US entry. When parent "
        "links are unavailable, a parent in the same SPM unit stands in for the "
        "child's parent. Supply monthly eligibility for midyear status changes "
        "or other known determinations. Supply overrides for every person in "
        "the simulation for the month, including other assistance units."
    )
    # PDF pages 28-30
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-200---Categorical-Eligibility-Requirements.pdf#page=28",
        "https://uscode.house.gov/us/usc/t22/s7105/",
        "https://uscode.house.gov/us/usc/t8/s1613/",
    )

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        citizen = status == statuses.CITIZEN
        qualified = person("is_citizen_or_legal_immigrant", year) & ~citizen
        exempt_status = _exempt_status(status)
        # The federal list sets the first possible coverage date. Virginia
        # needs an individual determination even after that date.
        federal = parameters(period).gov.hhs.tanf
        if "PAROLED_ONE_YEAR" in federal.bar_exempt_immigration_statuses:
            exempt_status |= (status == statuses.PAROLED_ONE_YEAR) & person(
                "va_tanf_refugee_equivalent_parole", period
            )
        federal_statuses = (
            parameters(period).gov.dhs.immigration.qualified_noncitizen_status
        )
        if "COFA_RESIDENT" in federal_statuses:
            exempt_status |= status == statuses.COFA_RESIDENT
        # VDSS 201.7(A)(2)(c): adjustment to permanent residence retains
        # the original exemption. Only inspect earlier supplied statuses.
        resident = status == statuses.LEGAL_PERMANENT_RESIDENT
        if np.any(resident):
            simulation = person.simulation
            for name in ("immigration_status", "immigration_status_str"):
                holder = simulation.get_holder(name)
                for prior in holder.get_input_periods(simulation.branch_name):
                    if prior.start < year.start:
                        exempt_status |= resident & _exempt_status(
                            person("immigration_status", prior)
                        )
        years_in_us = person("years_since_us_entry", year)
        waiting_period = federal.five_year_bar_years

        service = person("va_tanf_qualifying_military_service", period)
        lawfully_residing = qualified | (status == statuses.TPS)
        # VDSS 201.7 A.2.d covers lawful residents related to qualified aliens.
        # 8 USC 1613(b)(2)(C) covers qualified aliens regardless of the
        # service member's citizenship (us-va:tanf-service-member-citizenship).
        military_exception = (
            lawfully_residing & _service_connection(person, year, qualified & service)
        ) | (qualified & _service_connection(person, year, service))
        return (
            (citizen & person("is_citizen_or_legal_immigrant", year))
            | exempt_status
            | (qualified & (years_in_us >= waiting_period))
            | military_exception
        )


def _exempt_status(status):
    statuses = status.possible_values
    return (
        (status == statuses.REFUGEE)
        | (status == statuses.ASYLEE)
        | (status == statuses.DEPORTATION_WITHHELD)
        | (status == statuses.CUBAN_HAITIAN_ENTRANT)
        | (status == statuses.T_STATUS_OR_PRIMA_FACIE_APPLICATION)
    )


def _service_connection(person, year, served):
    linked_parent_served = _parent_served(person, year, served)
    # An explicit mother/father input need not set is_parent.
    reported_parent = person("is_mother", year) | person("is_father", year)
    available = unlinked_parent(person, year) | (
        reported_parent & (linked_child_count(person, year) == 0)
    )
    parent_served = where(
        has_parent_ids(person, year),
        linked_parent_served,
        person.spm_unit.sum(served & available) > (served & available),
    )
    # The SSI person-level marriage test also recognizes spouses living
    # apart and distinguishes a default marital unit from a real couple.
    married = person("is_ssi_married", year)
    spouse_served = (
        married
        & (person.marital_unit.nb_persons() == 2)
        & person.marital_unit.any(served & married)
    )
    unmarried_child_of_service_member = ~married & parent_served
    return served | spouse_served | unmarried_child_of_service_member


def _parent_served(person, year, served):
    # Deployment can separate households. Prefer a co-resident match and
    # accept a remote ID only when it is unique across the simulation.
    linked = has_parent_ids(person, year)
    if not np.any(linked) or not np.any(served):
        return np.zeros(person.count, dtype=bool)
    ids = person("person_id", year)
    unique, rows, counts = np.unique(ids, return_index=True, return_counts=True)
    military_ids = unique[(counts == 1) & served[rows] & (unique != 0)]
    result = np.zeros(person.count, dtype=bool)
    for name, local in zip(
        ("parent_1_id", "parent_2_id"), co_resident_parent_indices(person, year)
    ):
        parent = person(name, year)
        remote = (parent != ids) & np.isin(parent, military_ids)
        result |= where(local >= 0, served[local], remote)
    return result
