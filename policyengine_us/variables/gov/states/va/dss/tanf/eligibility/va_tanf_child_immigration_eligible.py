from policyengine_core.periods import period as to_period
from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    household_has_parent_ids,
    household_member_indices,
    linked_child_count,
    unlinked_parent,
)
from policyengine_us.tools.general import (
    has_input_for_period,
    has_input_or_carry_over,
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
        "Uses annual status and years since entry, including earlier exempt "
        "statuses for permanent residents. A parent link can reach a parent "
        "in another home with a unique ID. Across states the homes must share "
        "no IDs. An entered marriage to the named resident parent can "
        "establish a service exemption through a spouse in the home even "
        "when the child names an absent second parent. Links showing "
        "another close relationship rule out this route. "
        "For a child without links, retain the SPM unit parent rule. When "
        "nobody at home has a link, also count a co-resident head or spouse "
        "in the same SPM unit for a related tax dependent under 18 at least "
        "12 years younger. That claim doesn't count when someone else at "
        "home, except the filer's spouse, is at least 12 years older than "
        "the child, when someone else on the return or at home is a mother "
        "or father, when anyone in the home or on the return has the entry "
        "for grandparent care, or when the child is in "
        "foster care. Nor does it count when is_parent is false for the filer "
        "in a calculation that enters it for anyone, or when the filer's "
        "latest entry for own_children_in_household is zero. A count that is "
        "left out rules the filer out only when someone at home has a "
        "positive one. A stepparent with zero still counts through an entered "
        "marriage to a co-resident parent whom the child names. Enter both "
        "parent links to distinguish relatives. "
        "Supply monthly overrides for everyone for known determinations."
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
            lawfully_residing & _service_connection(person, period, qualified & service)
        ) | (qualified & _service_connection(person, period, service))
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


def _service_connection(person, period, served):
    year = period.this_year
    parent_served = _parent_served(person, year, served) | (
        _open_link_parent_served(person, period, served)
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


def _open_link_parent_served(person, period, served):
    # Keep the existing SPM unit rule for children with no links.
    year = period.this_year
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
    # Core groups everyone into a single "tax_unit" when no return is
    # supplied. The YAML builder does not retain the original situation.
    situation = getattr(person.simulation, "situation_input", None)
    returns = person.tax_unit.reference_entity.ids
    if situation is not None:
        has_return = bool(situation.get("tax_units"))
    else:
        has_return = not (len(returns) == 1 and returns[0] == "tax_unit")
    # Dependents are the other members of the return. A dependent input
    # for an adult affects the inferred roles, but also defaults that input
    # to false for children on unrelated returns in the same calculation.
    head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    age = person("age", year)
    # A link at home shows who the parents are, so a blank one then points to
    # another relative. Someone at home or on the return who raises a grandchild
    # shows that the filer is a grandparent.
    raises_grandchild = person("is_grandparent_raising_grandchild", year)
    dependent = (
        has_return
        & ~household_has_parent_ids(person, year)
        & ~head_or_spouse
        & (age < 18)
        & person("is_related_to_head_or_spouse", year)
        & ~person.household.any(raises_grandchild)
        & ~person.tax_unit.any(raises_grandchild)
        & ~person("is_in_foster_care", period)
    )
    filer = served & head_or_spouse & ~person("is_tax_unit_dependent", year)
    # Someone entered as no parent isn't the parent. An entry for one person
    # reads as false for everyone else in the run.
    if has_input_for_period(person.simulation, "is_parent", year):
        filer &= person("is_parent", year)
    # Neither is someone who entered zero own children. A filer who left the
    # count out isn't either if someone else at home has children.
    own_children = person("own_children_in_household", year)
    filer &= (own_children > 0) | (
        ~_entered_zero_children(person, year)
        & (person.household.sum(own_children) == 0)
    )
    unit = person.spm_unit.reference_entity.members_entity_id
    home = person.household.reference_entity.members_entity_id
    own_index = np.arange(person.count)
    # Without another possible parent at home, the survey shows at least nine
    # parents per other claimant overall among those who served. Among recent
    # noncitizens the weighted ratio is 2.7 own children per other child.
    # With one, it's as often someone else's, except beside an unmarried partner
    # (4.9 to one the filer's own). The filer's spouse isn't another adult here.
    old_enough = np.zeros(person.count, dtype=int)
    resident_first, resident_second = co_resident_parent_indices(person, year)
    named = np.maximum(resident_first, resident_second)
    other_id = where(resident_first >= 0, second, first)
    ids = person("person_id", year)
    # An unresolved ID may be duplicated at home rather than absent.
    absent = (resident_first >= 0) ^ (resident_second >= 0)
    for member in household_member_indices(person):
        old_enough += (member >= 0) & (age[member] - age >= _MIN_PARENT_AGE_GAP)
        absent &= (member < 0) | (ids[member] != other_id)
    spouse = np.full(person.count, -1)
    pair = person("is_ssi_married", year) & (person.marital_unit.nb_persons() == 2)
    for member in group_member_indices(person.marital_unit):
        spouse = where(pair & (member != own_index), member, spouse)
    parents_on_return = person.tax_unit.sum(reported) - reported
    parents_at_home = person.household.sum(reported) - reported
    for member in group_member_indices(person.tax_unit):
        partner = where(member >= 0, spouse[member], -1)
        partner_old_enough = (
            (partner >= 0)
            & (home[partner] == home)
            & (age[partner] - age >= _MIN_PARENT_AGE_GAP)
        )
        inferred |= (
            dependent
            & (member >= 0)
            & filer[member]
            & (unit[member] == unit)
            & (home[member] == home)
            & (age[member] - age >= _MIN_PARENT_AGE_GAP)
            & (old_enough - partner_old_enough == 1)
            & (parents_on_return == reported[member])
            & (parents_at_home == reported[member])
        )

    # Only an entered couple can identify the spouse of a named parent.
    couple = _entered_couple(person, year)
    result = open_link & inferred
    for member in group_member_indices(person.marital_unit):
        partner = where(couple & (member != own_index), member, -1)
        partner = where(named >= 0, partner[named], -1)
        marriage = served[partner] & _can_be_parent(person, year, partner)
        result |= marriage & (open_link | (absent & (home[partner] == home)))
    return result


def _entered_zero_children(person, year):
    # Core gives everyone who left the count out the same zero, so the entries
    # themselves have to tell which zeros are answers.
    name = "own_children_in_household"
    simulation = person.simulation
    if not has_input_or_carry_over(simulation, name, year):
        return np.zeros(person.count, dtype=bool)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people") or {}
    entries = [_latest_entry(inputs.get(name), year) for inputs in people.values()]
    # Values set for everyone at once, as from a dataset, are all answers.
    if not entries or person.count % len(entries):
        return person(name, year) == 0
    holder = simulation.get_holder(name)
    visible = simulation._get_visible_branch_names()
    writes = [
        period
        for branch, period in getattr(holder, "_ltss_set_inputs", ())
        if period.start <= year.start
        and branch in visible
        and has_input_for_period(simulation, name, period)
    ]
    # An axis replaces only its selected person's rows, even when no other
    # person supplied an answer. Later full arrays replace every row.
    axes = {}
    for group in (situation or {}).get("axes") or []:
        for axis in group:
            if axis["name"] == name:
                period = to_period(axis.get("period") or year)
                index = axis.get("index", 0)
                if period.start <= year.start and (
                    index not in axes or period.start > axes[index].start
                ):
                    axes[index] = period
    if not axes and not writes and all(value is None for _, value in entries):
        return person(name, year) == 0
    full = max(writes, key=lambda p: p.start, default=None)
    zero = np.zeros(person.count, dtype=bool)
    for index, (start, value) in enumerate(entries):
        source = axes.get(index)
        if full and (not source or full.start >= source.start):
            source = full
        rows = slice(index, None, len(entries))
        if source and (start is None or source.start >= start):
            zero[rows] = person(name, source)[rows] == 0
        else:
            zero[rows] = value == 0
    return zero


def _latest_entry(value, year):
    # Core carries an earlier year's entry forward and reads one for January as
    # the year's.
    if not isinstance(value, dict):
        return (year.start if value is not None else None), value
    starts = {
        to_period(key).start: entry for key, entry in value.items() if entry is not None
    }
    known = [start for start in starts if start <= year.start]
    return (max(known), starts[max(known)]) if known else (None, None)


def _share_a_parent(person, year, one, other):
    # Whether the people at two rows name the same parent.
    first, second = person("parent_1_id", year), person("parent_2_id", year)
    shared = np.zeros(len(one), dtype=bool)
    for link in (first, second):
        same = (link[one] == first[other]) | (link[one] == second[other])
        shared |= (link[one] != 0) & same
    return shared


def _can_be_parent(person, year, candidate):
    # Rule out a sibling, grandparent, aunt or uncle.
    child = np.arange(person.count)
    relative = _share_a_parent(person, year, child, candidate)
    slots = co_resident_parent_indices(person, year)
    for slot in slots:
        named = slot[child]
        above = np.any([other[named] == candidate for other in slots], axis=0)
        beside = _share_a_parent(person, year, named, candidate)
        relative |= (named >= 0) & (named != candidate) & (above | beside)
    return (candidate >= 0) & ~relative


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
