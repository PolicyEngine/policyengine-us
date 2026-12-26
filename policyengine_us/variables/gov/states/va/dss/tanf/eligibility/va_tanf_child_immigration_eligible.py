from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)


# Years by which someone has to be older than a child to be taken for a parent
# whom no link names.
_MIN_PARENT_AGE_GAP = 12


class va_tanf_child_immigration_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Virginia TANF immigration requirements for a child"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Uses annual immigration status and years since US entry. For a child "
        "without parent links, a parent in the same SPM unit who reports a "
        "child in own_children_in_household, is_mother or is_father stands in. "
        "Otherwise someone who served counts as the parent behind a blank link "
        "only if another entry points to them. That can be a marital unit with "
        "a parent whom the child names and lives with, or "
        "own_children_in_household. That number counts when it covers everyone "
        "at home who can be the reported child and doesn't name the parent "
        "already. Those are people with a blank link who are at least 12 years "
        "younger than the parent, and the spouse's children: people who name "
        "the spouse, or who have a blank link and are at least 12 years younger "
        "than the spouse. The spouse is the other member of an entered marital "
        "unit or, without one, the adult whom the model pairs with the parent on "
        "a return. The spouse's children don't count for a child who "
        "names the spouse too. For a child in another SPM unit, everyone "
        "younger in the parent's own unit counts, except someone who names the "
        "same parent as the parent does. The spouse in an entered marital unit "
        "never counts. Someone whom the links show as the child's grandparent, "
        "aunt or uncle is no parent. Living with the child or claiming the "
        "child, at home or from another home, isn't enough, because "
        "grandparents, uncles and siblings do that too. To settle it, enter the "
        "child's link to a mother or father who served. When a veteran or "
        "service member is another relative, enter both parent links, with a "
        "number nobody else in the simulation has for an absent parent. Do so "
        "above all when the veteran reports a stepchild who is older or less "
        "than 12 years younger, or whose links name two other people: the model "
        "can take another child for the reported one. "
        "A link counts at any age. For the spouse of "
        "a named parent, enter the couple's marital unit, under a name that "
        "neither of them has. Without it the model can't tell a couple from a "
        "parent and an adult child, or from siblings. Zero "
        "own_children_in_household counts as no information, whether entered "
        "or not. A link to a parent in another home counts when exactly one "
        "person in the simulation has that person id. A parent outside Virginia "
        "also needs a home that shares no person id with the child's home, so "
        "give everyone in the simulation a different one. Supply monthly "
        "eligibility for midyear status changes or other known determinations. "
        "Supply overrides for every person in the simulation for the month, "
        "including other assistance units."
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
        federal_statuses = parameters(
            period
        ).gov.dhs.immigration.qualified_noncitizen_status
        compact_exempt = "COFA_RESIDENT" in federal_statuses
        if compact_exempt:
            exempt_status |= status == statuses.COFA_RESIDENT
        # VDSS 201.7 A.3: a person who becomes a permanent resident is
        # evaluated under the original status, a Compact resident too
        # (us-va:tanf-adjusted-compact-resident). Only inspect earlier
        # supplied statuses.
        resident = status == statuses.LEGAL_PERMANENT_RESIDENT
        if np.any(resident):
            simulation = person.simulation
            for name in ("immigration_status", "immigration_status_str"):
                holder = simulation.get_holder(name)
                for prior in holder.get_input_periods(simulation.branch_name):
                    if prior.start < year.start:
                        original = person("immigration_status", prior)
                        exempt_status |= resident & (
                            _exempt_status(original)
                            | (compact_exempt & (original == statuses.COFA_RESIDENT))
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
    parent_served = _parent_served(person, year, served) | (
        _open_link_parent_served(person, year, served)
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
    # accept a remote ID only when it is unique across the simulation. When two
    # homes each number their people from 1, a stranger can have the number of
    # an absent parent, so outside Virginia the homes can't share any number.
    linked = has_parent_ids(person, year)
    if not np.any(linked) or not np.any(served):
        return np.zeros(person.count, dtype=bool)
    ids = person("person_id", year)
    unique, rows, counts = np.unique(ids, return_index=True, return_counts=True)
    military_ids = unique[(counts == 1) & served[rows] & (unique != 0)]
    in_virginia = _in_virginia(person, year)
    result = np.zeros(person.count, dtype=bool)
    for name, local in zip(
        ("parent_1_id", "parent_2_id"), co_resident_parent_indices(person, year)
    ):
        parent = person(name, year)
        remote = (parent != ids) & np.isin(parent, military_ids)
        row = rows[np.minimum(np.searchsorted(unique, parent), len(unique) - 1)]
        if np.any(remote & ~in_virginia[row]):
            remote &= in_virginia[row] | ~_homes_share_an_id(person, ids, row)
        result |= where(local >= 0, served[local], remote)
    return result


def _in_virginia(person, year):
    return person.household("state_code_str", year) == "VA"


def _homes_share_an_id(person, ids, other):
    # Whether anyone at home has the id of someone in the other row's home.
    # Ids are 32-bit, so home and id fit one 64-bit key.
    home = person.household.reference_entity.members_entity_id.astype(np.int64) * 2**32
    shared = np.zeros(person.count, dtype=bool)
    for member in household_member_indices(person):
        known = (member >= 0) & (ids[member] != 0)
        shared |= known & np.isin(home[other] + ids[member], home + ids)
    return shared


def _open_link_parent_served(person, year, served):
    # A blank link means an unknown parent. Someone who served stands in only
    # when an entry points to them. Living with the child or claiming the child
    # doesn't, because other relatives do that too.
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    open_link = (first == 0) | (second == 0) | (first == second)
    linked = linked_child_count(person, year)
    # An explicit mother/father input need not set is_parent.
    reported = person("is_mother", year) | person("is_father", year)
    unlinked = unlinked_parent(person, year)
    parent = served & (unlinked | (reported & (linked == 0)))
    # For a child without links, such a parent in the SPM unit stands in.
    in_unit = parent & _in_virginia(person, year)
    inferred = ~has_parent_ids(person, year) & (person.spm_unit.sum(in_unit) > in_unit)
    # Otherwise the number of children the parent reports has to cover everyone
    # at home who can be one of them. If it doesn't, the reported child can be
    # the named parent, a cousin or a stepchild.
    # Counted apart: those who can be the parent's own children, those who can be
    # the spouse's, and anyone else younger in the parent's SPM unit.
    couple = _entered_couple(person, year)
    own_index = np.arange(person.count)
    spouse = person("ssi_co_resident_spouse_index", year)
    for member in group_member_indices(person.marital_unit):
        # The spouse in an entered marital unit can live elsewhere.
        spouse = where(couple & (member != own_index) & (member >= 0), member, spouse)
    ids = person("person_id", year)
    home = person.household.reference_entity.members_entity_id
    named_first, named_second = co_resident_parent_indices(person, year)

    def names(child, parent):
        # A link that nobody at home has can name a parent who lives elsewhere.
        away = home[child] != home[parent]
        named = np.zeros(len(child), dtype=bool)
        for link, slot in ((first, named_first), (second, named_second)):
            number = (link[child] != 0) & (link[child] == ids[parent])
            named |= (slot[child] == parent) | (away & (slot[child] < 0) & number)
        return (child >= 0) & (parent >= 0) & named

    age = person("age", year)
    unit = person.spm_unit.reference_entity.members_entity_id
    parents = np.flatnonzero(parent)
    partner = spouse[parents]
    own_children, step_children, others = np.zeros((3, person.count), dtype=int)
    for members in household_member_indices(person):
        member = members[parents]
        listed = (member == parents) | names(member, parents)
        possible = (member >= 0) & ~listed & ~(couple[parents] & (member == partner))
        own = open_link[member] & _can_be_parent(person, year, parents, member)
        step = names(member, partner) | (
            open_link[member] & _can_be_parent(person, year, partner, member)
        )
        younger = (unit[member] == unit[parents]) & (age[member] < age[parents])
        sibling = _share_a_parent(person, year, member, parents)
        own_children[parents] += possible & own
        step_children[parents] += possible & ~own & step
        others[parents] += possible & ~own & ~step & younger & ~sibling
    unlinked_children = person("own_children_in_household", year) - linked
    for member in household_member_indices(person):
        # The spouse's children don't matter for a child who names the spouse
        # too, and others in the parent's SPM unit only for a child outside it.
        needed = (
            own_children[member]
            + where(names(own_index, spouse[member]), 0, step_children[member])
            + where(unit[member] == unit, 0, others[member])
        )
        settled = parent[member] & (unlinked_children[member] >= needed)
        child = np.flatnonzero(settled & open_link)
        inferred[child] |= _can_be_parent(person, year, member[child], child)
    # Beside a parent the child names at home, that parent's spouse stands in,
    # unless the links account for every child the spouse reports. An entered
    # marital unit has to show the couple: anyone else can be the named parent's
    # own parent or sibling.
    filer = served & person("is_tax_unit_head_or_spouse", year)
    stand_in = filer & ~(person("is_parent", year) & ~unlinked)
    named = np.maximum(named_first, named_second)
    for member in group_member_indices(person.marital_unit):
        # The named parent's spouse, on the child's row.
        partner = where(couple & (member != own_index), member, -1)
        partner = where(named >= 0, partner[named], -1)
        inferred |= (stand_in & couple)[partner] & _can_be_parent(person, year, partner)
    return open_link & inferred


def _share_a_parent(person, year, one, other):
    # Whether the people at two rows name the same parent.
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    shared = np.zeros(len(one), dtype=bool)
    for link in (first, second):
        same = (link[one] == first[other]) | (link[one] == second[other])
        shared |= (link[one] != 0) & same
    return shared


def _can_be_parent(person, year, candidate, child=None):
    """Whether nothing rules out the person at each candidate row as a parent.

    The child is each row's own person unless other rows are given. Two people
    who name the same parent are siblings. A parent or sibling of someone whom
    the child names at home is the child's grandparent, aunt or uncle. The model
    also doesn't take someone less than 12 years older than the child for a
    parent. That gap is an assumption, and a parent link counts at any age.
    """
    if child is None:
        child = np.arange(person.count)
    relative = _share_a_parent(person, year, child, candidate)
    slots = co_resident_parent_indices(person, year)
    for slot in slots:
        named = slot[child]
        above = np.any([other[named] == candidate for other in slots], axis=0)
        beside = _share_a_parent(person, year, named, candidate)
        relative |= (named >= 0) & (named != candidate) & (above | beside)
    age = person("age", year)
    older = age[candidate] - age[child] >= _MIN_PARENT_AGE_GAP
    return (candidate >= 0) & (child >= 0) & older & ~relative


def _entered_couple(person, year):
    # When a household leaves out marital units, tools/marital_units.py pairs
    # the oldest adults on a return, who can be a parent and an adult child or
    # siblings, and names the unit after one of them. is_ssi_married counts
    # that pair too, so the name has to tell it from an entered couple.
    # Datasets number their units and always supply them.
    couple = person("is_ssi_married", year) & (person.marital_unit.nb_persons() == 2)
    names = np.asarray(person.ids)
    if names.dtype.kind != "U":
        return couple
    unit = person.marital_unit.reference_entity
    named_after = np.asarray(unit.ids)[unit.members_entity_id] == names
    return couple & ~person.marital_unit.any(named_after)
