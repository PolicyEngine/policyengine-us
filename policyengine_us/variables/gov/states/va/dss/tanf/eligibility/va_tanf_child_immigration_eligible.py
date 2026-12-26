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
        "Uses annual immigration status and years since US entry. When a parent "
        "link is blank, someone who served counts as the child's parent only if "
        "another entry points to them. That can be a child they report in "
        "own_children_in_household, is_mother or is_father whom no link accounts "
        "for, a marital unit with a parent whom the child names and lives with, "
        "or a tax unit in another home that claims the child as a related "
        "dependent. Someone who reports children from another SPM unit in the "
        "home counts only if they report at least as many as the home has "
        "people who can be their children. Living with the child or claiming "
        "the child at home isn't enough, because grandparents, uncles and "
        "siblings do that too. To settle it, enter the child's link to a mother "
        "or father who served. When a veteran or service member is another "
        "relative, enter both parent links, with a number nobody else in the "
        "simulation has for an absent parent. A link counts at any age. Without "
        "one, nobody counts who names the same parent as the child or who is "
        "less than 12 years older than the child, with one exception: for a "
        "child without links, a parent in the same SPM unit who reports a child "
        "counts at any age, unless a younger child at home can be the reported "
        "one. For the spouse of a named parent, enter the couple's marital unit, "
        "under a name that neither of them has. Without it the model can't "
        "tell a couple from a parent and an adult child, or from siblings. Zero "
        "own_children_in_household counts as no information, whether entered "
        "or not. A link to a parent in another home counts when "
        "exactly one person in the simulation has that person id, so give "
        "everyone in the simulation a different one. Supply monthly eligibility "
        "for midyear status changes or other known determinations. Supply "
        "overrides for every person in the simulation for the month, including "
        "other assistance units."
    )
    # PDF pages 28-30
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-200---Categorical-Eligibility-Requirements.pdf#page=28",
        "https://uscode.house.gov/us/usc/t22/s7105/",
        "https://uscode.house.gov/us/usc/t8/s1613/",
        "https://uscode.house.gov/us/usc/t26/s152/#e",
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


def _open_link_parent_served(person, year, served):
    # A blank link means an unknown parent. Someone who served stands in only
    # when an entry points to them. Living with the child or claiming the child
    # at home doesn't, because other relatives do that too.
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    no_link = (first == 0) & (second == 0)
    open_link = (first == 0) | (second == 0) | (first == second)
    linked = linked_child_count(person, year)
    unlinked = unlinked_parent(person, year)
    # An explicit mother/father input need not set is_parent.
    reported = person("is_mother", year) | person("is_father", year)
    parent = served & (unlinked | (reported & (linked == 0)))
    unlinked_children = person("own_children_in_household", year) - linked
    # Count the people at home whom each parent's report can mean.
    age = person("age", year)
    spouse = person("ssi_co_resident_spouse_index", year)
    couple = _entered_couple(person, year)
    own_index = np.arange(person.count)
    possible_children = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        possible_children += (
            open_link[member]
            & ~(couple & (member == spouse))
            & _can_be_parent(person, year, own_index, child=member)
        )
    # When they are fewer than the parent reports, a child without links in the
    # same SPM unit is one of the parent's children whatever the age gap.
    any_gap = parent & (possible_children < np.maximum(unlinked_children, 1))
    inferred = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        inferred |= parent[member] & _can_be_parent(person, year, member)
        older = (member >= 0) & (age[member] > age)
        inferred |= any_gap[member] & older & no_link
    # A parent in another SPM unit counts when everyone at home who can be the
    # parent's child is one, and nobody in the parent's own unit can be. Anyone
    # younger there with a blank link can be, except the parent's spouse.
    child_in_unit = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.spm_unit):
        younger = (member >= 0) & (age[member] < age)
        child_in_unit |= younger & open_link[member] & (member != spouse)
    child_elsewhere = (
        parent
        & (unlinked_children > 0)
        & (unlinked_children >= possible_children)
        & ~child_in_unit
    )
    for member in household_member_indices(person):
        inferred |= child_elsewhere[member] & _can_be_parent(person, year, member)
    # Beside a parent the child names at home, that parent's spouse stands in,
    # unless the links account for every child the spouse reports. An entered
    # marital unit has to show the couple: anyone else can be the named parent's
    # own parent or sibling.
    filer = served & person("is_tax_unit_head_or_spouse", year)
    stand_in = filer & ~(person("is_parent", year) & ~unlinked)
    named = np.maximum(*co_resident_parent_indices(person, year))
    for member in group_member_indices(person.marital_unit):
        # The named parent's spouse, on the child's row.
        partner = where(couple & (member != own_index), member, -1)
        partner = where(named >= 0, partner[named], -1)
        inferred |= (stand_in & couple)[partner] & _can_be_parent(person, year, partner)
    # A filer who claims a related dependent in another home can be the
    # noncustodial parent (26 USC 152(e)).
    home = person.household.reference_entity.members_entity_id
    claimed = np.zeros(person.count, dtype=bool)
    for member in group_member_indices(person.tax_unit):
        elsewhere = filer[member] & (home[member] != home)
        claimed |= elsewhere & _can_be_parent(person, year, member)
    dependent = person("is_tax_unit_dependent", year) & person(
        "is_related_to_head_or_spouse", year
    )
    return open_link & (inferred | (dependent & claimed))


def _can_be_parent(person, year, candidate, child=None):
    """Whether nothing rules out the person at each candidate row as a parent.

    The child is each row's own person unless other rows are given. Two people
    who name the same parent are siblings. The model also doesn't take someone
    less than 12 years older than the child for a parent. That gap is an
    assumption, and a parent link counts at any age.
    """
    if child is None:
        child = np.arange(person.count)
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    siblings = np.zeros(person.count, dtype=bool)
    for link in (first, second):
        same = (link[child] == first[candidate]) | (link[child] == second[candidate])
        siblings |= (link[child] != 0) & same
    age = person("age", year)
    older = age[candidate] - age[child] >= _MIN_PARENT_AGE_GAP
    return (candidate >= 0) & (child >= 0) & older & ~siblings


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
