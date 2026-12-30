from policyengine_us.model_api import *

from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    possible_parent,
)


def _identified_caretakers(
    person, year, links, age, filer, responsible, tax_unit_has_child
):
    """Resolve counts only when every remaining possible child is needed."""
    index = np.arange(person.count)
    counts = person("own_children_in_household", year)
    remaining = counts - linked_child_count(person, year)
    slots = (person("parent_1_id", year) == 0).astype(int) + (
        person("parent_2_id", year) == 0
    )
    tax = person.tax_unit.reference_entity.members_entity_id
    spm = person.spm_unit.reference_entity.members_entity_id
    possible = np.zeros(person.count, dtype=int)
    # Count siblings even if too old for care, including a claimed adult
    # daughter who could account for her mother's entire count.
    for child in household_member_indices(person):
        possible += (
            (child >= 0)
            & (slots[child] > 0)
            & (age - age[child] >= PARENT_AGE_GAP)
            & ~(links[:, child] == index).any(axis=0)
        )
    decisive = (remaining > 0) & (remaining == possible)
    inferred = np.zeros(person.count, dtype=int)
    counted_parents = np.full_like(links, -1)
    dependent = np.zeros(person.count, dtype=bool)
    counted_dependent = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        other = (member >= 0) & (member != index)
        same_return = tax[member] == tax
        named = (links == member).any(axis=0)
        designated = responsible[member] & (
            same_return | ((spm[member] == spm) & ~tax_unit_has_child[member])
        )
        claimed = other & same_return & ~filer[member]
        dependent |= claimed & (named | designated)
        counted = (
            other
            & decisive[member]
            & ~named
            & (slots > 0)
            & (age[member] - age >= PARENT_AGE_GAP)
        )
        # Hold at most two candidates. Discard both below if the counts
        # would require more parents than there are open slots.
        add_parent = counted & (inferred < 2)
        counted_parents[inferred[add_parent], index[add_parent]] = member[add_parent]
        inferred += counted
        counted_dependent |= counted & claimed
    consistent = (inferred <= slots) & (slots + (links >= 0).sum(axis=0) == 2)
    counted_parents[:, ~consistent] = -1
    return counted_parents, dependent | (consistent & counted_dependent)


class nc_scca_child_caretaker_need_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "All identified caretakers of this child have an NC SCCA need"
    defined_for = StateCode.NC
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.0905.pdf",
        # PDF pages 4-11
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=4",
        # PDF pages 5-7
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=5",
    )

    def formula(person, period, parameters):
        year = period.this_year
        eligible_child = person("nc_scca_child_eligible", period)
        links = np.stack(co_resident_parent_indices(person, year))
        linked = links >= 0
        link_count = linked.sum(axis=0)
        tax_id = person.tax_unit.reference_entity.members_entity_id
        spm_id = person.spm_unit.reference_entity.members_entity_id
        filer = person("is_tax_unit_head_or_spouse", year)
        linked_claimant = np.any(
            linked & (tax_id[links] == tax_id) & filer[links], axis=0
        )
        missing_parent = possible_parent(person, year)
        responsible = person("nc_scca_is_responsible_adult", period)
        tax_unit_has_child = person.tax_unit.any(eligible_child)
        incarcerated = person("is_incarcerated", period)

        days = person("nc_scca_activity_continuation_days_elapsed", period)
        limit = parameters(
            period
        ).gov.states.nc.ncdhhs.scca.need.activity_continuation_days
        # .0905(b): the agency decides who can't work and can't provide care.
        # An adult who can't care for themselves can't care for a child. For an
        # adult on SSI or disability benefits, the entries don't show whether they
        # can provide care, so they count when no finding is entered.
        disability_benefits = add(
            person, year, ["social_security_disability", "disability_benefits"]
        )
        incapacity = (
            person("nc_scca_adult_incapacity", period)
            | person("is_incapable_of_self_care", year)
            | (disability_benefits > 0)
            | person("receives_ssi", period)
        )
        entered_need = (
            person("nc_scca_employment_eligible", period)
            | person("nc_scca_education_eligible", period)
            | incapacity
            | person("nc_scca_has_work_first_referral", period)
            | person("nc_scca_in_seasonal_work_break", period)
            | ((days >= 0) & (days < limit))
        )
        # SSI that the model works out can rest on age alone.
        has_need = entered_need | (person("ssi", period) > 0)

        active_link = linked & ~incarcerated[links]
        has_caretaker = active_link.any(axis=0)
        lacks_need = (active_link & ~has_need[links]).any(axis=0)
        own_index = np.arange(person.count)
        # Without a parent id or an entered caretaker, the entries can't tell
        # whether a claiming grandparent raises the child or an adult whom the
        # grandparent claims too. That adult's need counts if they can be the
        # parent: grown when the child was born, or entered with an own child.
        unnamed = ~has_parent_ids(person, year) & ~person.household.any(responsible)
        age = person("age", year)
        # First full service month after the June 30, 2025 Chapter 5 revision.
        revised = period.start >= (2025, 7, 1)
        if revised:
            counted_parents, dependent = _identified_caretakers(
                person, year, links, age, filer, responsible, tax_unit_has_child
            )
            marital = person.marital_unit.reference_entity.members_entity_id
            parents = np.vstack((links, counted_parents))
            unnamed &= ~(counted_parents >= 0).any(axis=0)
        claimed_adult_has_need = np.zeros(person.count, dtype=bool)
        # A child whom nobody at home claims may be with any adult there. A couple
        # needs a reason each, as for a child they claim.
        idle_filer = filer & ~has_need & ~incarcerated
        relative = entered_need & ~person.tax_unit.any(idle_filer)
        relative_has_need = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            co_resident = (member >= 0) & (member != own_index)
            same_tax_unit = tax_id[member] == tax_id
            # A partial link can leave a claiming parent or spouse unidentified.
            claiming = (
                same_tax_unit
                & filer[member]
                & ~eligible_child[member]
                & (link_count < 2)
                & ((link_count == 0) | linked_claimant | missing_parent[member])
            )
            # A custodian without a child in their tax unit can be identified
            # through the child's SPM unit.
            custodian = responsible[member] & (
                same_tax_unit
                | ((spm_id[member] == spm_id) & ~tax_unit_has_child[member])
            )
            if revised:
                # Include each identified parent and their spouse. Claiming
                # a dependent caretaker alone does not make a filer a parent.
                parent_or_spouse = (
                    (parents >= 0) & (marital[parents] == marital[member])
                ).any(axis=0)
                claiming = (claiming & ~dependent) | parent_or_spouse
            caretaker = co_resident & (claiming | custodian) & ~incarcerated[member]
            has_caretaker |= caretaker
            lacks_need |= caretaker & ~has_need[member]
            adult = co_resident & (age[member] >= 18) & ~incarcerated[member]
            relative_has_need |= adult & relative[member]
            can_be_parent = (age[member] - age >= 18) | missing_parent[member]
            claimed_adult = adult & same_tax_unit & ~filer[member] & can_be_parent
            claimed_adult_has_need |= claimed_adult & has_need[member]
        need_met = where(
            has_caretaker,
            ~lacks_need | (unnamed & claimed_adult_has_need),
            relative_has_need,
        )
        return eligible_child & need_met
