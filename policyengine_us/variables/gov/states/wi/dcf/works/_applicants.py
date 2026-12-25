from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    household_has_parent_ids,
    household_member_indices,
    linked_child_count,
)


def dependent_children(person, period, parameters):
    p = parameters(period).gov.states.wi.dcf.works.eligibility.child_age_limit
    return person("age", period.this_year) < where(
        person("is_in_secondary_school", period), p.student, p.non_student
    )


def claims_co_resident_child(person, period, children):
    year = period.this_year
    dependent = children & person("is_tax_unit_dependent", year)
    tax_unit = person.tax_unit.reference_entity.members_entity_id
    has_dependent = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        has_dependent |= (
            (member >= 0) & (tax_unit[member] == tax_unit) & dependent[member]
        )
    return has_dependent & person("is_tax_unit_head_or_spouse", year)


def custodial_applicants(person, period, parameters):
    year = period.this_year
    children = dependent_children(person, period, parameters)
    custodial = person("wi_works_custodial_parent", period) & person.household.any(
        children
    )
    # Core stores a supplied is_parent array for the whole population and
    # fills unspecified rows with false.
    if has_input_for_period(person.simulation, "is_parent", year):
        return custodial
    use_claimant = ~household_has_parent_ids(person, year) & ~person.spm_unit.any(
        custodial
    )
    return custodial | (
        use_claimant & claims_co_resident_child(person, period, children)
    )


def qualified_applicants(person, period):
    year = period.this_year
    on_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
    # The state's ordinary supplement follows federal SSI. Read reported
    # amounts for state-only recipients, including in years before SSP is modeled.
    if has_input_for_period(person.simulation, "wi_ssp", period):
        on_ssi |= person("wi_ssp", period) > 0
    on_ssdi = person("wi_works_receives_ssdi", period)
    return (
        person("is_adult", year)
        & person("wi_works_immigration_status_eligible", year)
        & ~on_ssi
        & ~on_ssdi
    )


def arp_applicants(person, period, placement, custodial, qualified):
    if not placement.arp_available:
        return np.zeros(person.count, dtype=bool)
    year = period.this_year
    married = (person.marital_unit.nb_persons() > 1) | person("is_separated", year)
    # A reported married filing status can identify a spouse who lives elsewhere.
    if has_input_for_period(person.simulation, "filing_status", year):
        status = person.tax_unit("filing_status", year)
        married |= person("is_tax_unit_head_or_spouse", year) & (
            (status == status.possible_values.JOINT)
            | (status == status.possible_values.SEPARATE)
        )
    return (
        person("is_pregnant", period)
        & (
            person("current_pregnancy_month", period)
            >= placement.arp_pregnancy_month_threshold
        )
        & person("wi_works_verified_at_risk_pregnancy", period)
        & qualified
        & ~custodial
        & ~married
    )


def cmc_applicants(person, period, parameters, placement, custodial, qualified):
    year = period.this_year
    infants = person("age", year) * WEEKS_IN_YEAR <= placement.cmc_infant_age_limit
    has_infant = where(
        household_has_parent_ids(person, year),
        linked_child_count(person, year, infants) > 0,
        claims_co_resident_child(person, period, infants),
    )
    applicant = has_infant & custodial & qualified
    if not placement.cmc_excludes_other_group_adult:
        return applicant

    bars_cmc = person("is_adult", year) & (
        (custodial & qualified)
        | person("wi_works_in_unsubsidized_employment", period)
        | person("wi_works_in_employment_position", period)
    )

    # A spouse need not be the infant's parent or share the applicant's SPM unit.
    row = np.arange(person.count)
    home = person.household.reference_entity.members_entity_id
    blocked = np.zeros(person.count, dtype=bool)
    for spouse in group_member_indices(person.marital_unit):
        blocked |= (
            (spouse >= 0) & (spouse != row) & (home[spouse] == home) & bars_cmc[spouse]
        )

    # Co-parents share a dependent child. Match both identities in the home.
    first, second = co_resident_parent_indices(person, year)
    shared_child = (
        dependent_children(person, period, parameters) & (first >= 0) & (second >= 0)
    )
    for parent, other in ((first, second), (second, first)):
        blocked[parent[shared_child & bars_cmc[other]]] = True
    return applicant & ~blocked
