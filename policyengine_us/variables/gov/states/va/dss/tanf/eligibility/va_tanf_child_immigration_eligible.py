from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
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
        "or cases such as survivor eligibility that require additional facts."
    )
    # PDF pages 28-30
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-200---Categorical-Eligibility-Requirements.pdf#page=28"

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year)
        statuses = status.possible_values
        citizen = status == statuses.CITIZEN
        qualified = person("is_citizen_or_legal_immigrant", year) & ~citizen
        exempt_status = _exempt_status(status)
        exempt_status |= (status == statuses.PAROLED_ONE_YEAR) & person(
            "va_tanf_refugee_equivalent_parole", period
        )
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
        waiting_period = parameters(period).gov.hhs.tanf.five_year_bar_years

        served = qualified & person("va_tanf_qualifying_military_service", period)
        parent_1, parent_2 = co_resident_parent_indices(person, year)
        linked_parent_served = ((parent_1 >= 0) & served[parent_1]) | (
            (parent_2 >= 0) & served[parent_2]
        )
        parent = person("is_mother", year) | person("is_father", year)
        parent_served = where(
            has_parent_ids(person, year),
            linked_parent_served,
            person.spm_unit.any(served & parent),
        )
        marital_unit_size = person.marital_unit.nb_persons()
        spouse_served = (marital_unit_size == 2) & person.marital_unit.any(served)
        unmarried_child_of_service_member = (marital_unit_size == 1) & parent_served
        # TPS is a lawful status for this proxy. It qualifies only through the
        # military-family exception.
        lawfully_residing = qualified | (status == statuses.TPS)
        military_exception = lawfully_residing & (
            served | spouse_served | unmarried_child_of_service_member
        )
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
    )
