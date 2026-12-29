from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
    linked_child_count,
    unlinked_parent,
)

# These carry over to later years. An is_parent entry holds for its own year only,
# because that variable has a formula.
CARRIED_OVER = ("own_children_in_household", "person_id", "parent_1_id", "parent_2_id")


def entry_key(period):
    """Core stores a short selector as a year starting on the selected date."""
    return period.start, period.size if period.unit == YEAR else 1


def own_entry(person, name, year, day, arrivals=None, ids=None):
    """Each person's own newest entry for a yearly input, and who has one.

    Core fills in the people whom a household's entries leave out, so only the
    entries tell a blank from an entered 0. A data file has no such entries:
    there every row counts as entered. A child count is read as it stands on
    ``day``, the first day of a month in ``year``.
    """
    simulation = person.simulation
    value, entered = person(name, year), person.filled_array(False)
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people") or {}
    if rows and person.count % len(rows):
        rows = {}
    default = getattr(simulation, "_ltss_builder_default_period", None) or year
    starts = []
    for row in rows.values():
        entry = (row or {}).get(name)
        if not isinstance(entry, dict):
            entry = {default: entry}
        given = [to_period(k) for k, v in entry.items() if v is not None]
        # An entry for two years at once starts with the first of them.
        starts.append({entry_key(p) for p in given})
    for group in (situation or {}).get("axes") or ():
        for axis in group or ():
            if not isinstance(axis, dict) or axis.get("name") != name:
                continue
            index = axis.get("index") or 0
            if 0 <= index < len(starts):
                starts[index].add(entry_key(to_period(axis.get("period") or default)))
    first = 0 if name in CARRIED_OVER else year.start.year
    last = year.start.year
    holder = simulation.get_holder(name)
    # The model records each array that is set after the calculation was built. Such
    # an array answers for everybody, also if it repeats the entries.
    set_later = {
        (branch, entry_key(when))
        for branch, when in getattr(holder, "_ltss_set_inputs", None) or ()
    }
    # Somebody's person_id is the same in every year, so one for a later year counts
    # for a person who has no earlier one.
    inputs = [
        entry
        for entry in holder.get_input_periods(simulation.branch_name)
        if first <= entry.start.year
        and (entry.start.year <= last or name == "person_id")
    ]
    # The newest year up to this one comes last and replaces the others. Core doesn't
    # read an entry for a later month of the year itself. Here it counts for a person
    # who has no other for that year, so it comes before one from January.
    inputs.sort(
        key=lambda x: (
            x.start.year <= last,
            x.start.year,
            x.start <= year.start,
            x.start,
        )
    )
    if name == "own_children_in_household":
        # A child count for a later month decides from that month on. For the months
        # before, the newest count that began by then holds. Only a person without
        # one has the earliest later count for them.
        began = [entry for entry in inputs if entry.start <= day]
        later = [entry for entry in inputs if entry.start > day]
        later.sort(key=lambda x: x.start, reverse=True)
        inputs = later + sorted(began, key=lambda x: x.start)
    reports = []
    for entry in inputs:
        stored, key = person(name, entry), entry_key(entry)
        own = person.filled_array(True)
        replaced = (
            set_later
            and (holder._branch_storing(entry, simulation.branch_name), key)
            in set_later
        )
        if starts and not replaced:
            own = np.resize([key in dates for dates in starts], person.count)
        reports.append((entry.start, stored, own))
        value = where(own, stored, value)
        entered = entered | own

    if arrivals is not None and name == "own_children_in_household":
        # A first positive report can cover the whole year. Only a transition
        # from a reported zero beside a known parent dates an arrival.
        zero = person.filled_array(False)
        positive = person.filled_array(False)
        for start, stored, own in sorted(reports, key=lambda r: r[0]):
            if start > year.start:
                arrives = own & (stored > 0) & zero & person.spm_unit.any(positive)
                if np.any(arrives):
                    arrivals[start] = arrives
            zero = where(own, stored == 0, zero)
            positive = where(own, stored > 0, positive)
    elif arrivals and name in ("parent_1_id", "parent_2_id", "is_parent"):
        # Keep the usual yearly precedence except for a new link or status
        # corroborated by that same adult's change of count.
        prior = np.zeros_like(value)
        for start, stored, own in sorted(reports, key=lambda r: r[0]):
            if start in arrivals:
                arriving = arrivals[start]
                if name == "is_parent":
                    matched = own & stored & arriving
                else:
                    matched = person.filled_array(False)
                    for member in group_member_indices(person.household):
                        matched |= (
                            (member >= 0) & arriving[member] & (stored == ids[member])
                        )
                    matched &= own & (stored != 0)
                value = where(matched, stored if start <= day else prior, value)
            prior = where(own, stored, prior)
    return value, entered


def parent_rows(person, year):
    """Rows of the co-residents whom each person's two parent IDs name.

    This gives what the shared lookup gives. That one reads the ids of one year for
    everybody, so it can't be used if somebody's own newest ids are others.
    """
    own_index = np.arange(person.count)
    person_id = person("person_id", year)
    rows = []
    for name in ("parent_1_id", "parent_2_id"):
        parent_id = person(name, year)
        row, matches = person.filled_array(-1), person.filled_array(0)
        for member in group_member_indices(person.household):
            named = (member >= 0) & (member != own_index)
            named &= (parent_id != 0) & (parent_id == person_id[member])
            row = where(named, member, row)
            matches = matches + named
        rows.append(where(matches == 1, row, -1))
    first, second = rows
    return first, where(second == first, -1, second)


class OwnEntries:
    """A person whose entries about parents are read person by person.

    Core stores one array for each year with an entry, with the default for
    everybody who has none, and reads the newest year for all. So another person's
    newer entry, in this home or in another one, would turn an earlier answer into
    a blank. Here each person's own newest entry holds. Everything else is read
    from ``person`` itself.
    """

    def __init__(self, person, year, day):
        self.person = person
        self.values, entered = {}, {}
        arrivals = {}
        for name in ("own_children_in_household", "person_id"):
            self.values[name], entered[name] = own_entry(
                person, name, year, day, arrivals
            )
        # Without an entry, the model numbers the rows, and a row number can be
        # somebody's entered ID. Beside somebody with an ID, a person without one has
        # none here. If nobody in the home has one, the place in the home is the ID.
        numbered = entered["person_id"]
        self.values["person_id"] = select(
            [numbered, person.household.any(numbered)],
            [self.values["person_id"], 0],
            person.household.reference_entity.members_position,
        )
        for name in ("parent_1_id", "parent_2_id", "is_parent"):
            self.values[name], entered[name] = own_entry(
                person, name, year, day, arrivals, self.values["person_id"]
            )
        # Without an entry, the model works parent status out from the entries as Core
        # reads them. Here it follows the person's own child count.
        self.values["is_parent"] = where(
            entered["is_parent"],
            self.values["is_parent"],
            self.values["own_children_in_household"] > 0,
        )
        if any(np.any(self(n, year) != person(n, year)) for n in CARRIED_OVER[1:]):
            first, second = parent_rows(self, year)
            self.values["co_resident_parent_1_index"] = first
            self.values["co_resident_parent_2_index"] = second

    def __call__(self, name, period):
        return self.values[name] if name in self.values else self.person(name, period)

    def __getattr__(self, name):
        return getattr(self.person, name)


def counted_parents(person, year, day):
    """Who counts as a parent in ``year``, with the child counts as of ``day``."""
    person = OwnEntries(person, year, day)
    dependent = person("is_tax_unit_dependent", year)
    child = dependent & person("is_child", year)
    parent = (linked_child_count(person, year, child) > 0) | unlinked_parent(
        person, year
    )
    # An is_parent input in another household can mask this child count.
    parent |= person("own_children_in_household", year) > linked_child_count(
        person, year
    )
    filer = person("is_tax_unit_head_or_spouse", year) & ~dependent
    caregiver = parent | (filer & person.tax_unit.any(child))

    # A spouse can file separately but must live in the same SPM unit.
    marital_unit = person.marital_unit
    unit_id = person.spm_unit.reference_entity.members_entity_id
    couple = (marital_unit.nb_persons() == 2) & (
        marital_unit.min(unit_id) == marital_unit.max(unit_id)
    )
    spouse = couple & ~dependent & marital_unit.any(caregiver & ~dependent)
    identified = caregiver | spouse
    return where(person.spm_unit.any(parent), identified, filer)


def child_count_changes(person, year):
    """Which families need a calculated monthly roster.

    An entered ma_ccfa_is_parent holds for the whole year instead.
    """
    simulation = person.simulation

    def starts(name):
        holder = simulation.get_holder(name)
        return [x.start for x in holder.get_input_periods(simulation.branch_name)]

    if year.start in starts("ma_ccfa_is_parent"):
        # Core supplies false for every missing row beside an annual roster.
        _, supplied = own_entry(person, "ma_ccfa_is_parent", year, year.start)
        return ~person.spm_unit.any(supplied)
    later = any(
        year.start < x <= year.stop for x in starts("own_children_in_household")
    )
    return person.filled_array(later)


class ma_ccfa_is_parent(Variable):
    value_type = bool
    entity = Person
    label = "Massachusetts CCFA parent of an applying child"
    definition_period = YEAR
    defined_for = StateCode.MA
    documentation = (
        "606 CMR 10.02 and 10.04. Count parents of dependent children, "
        "their spouses and tax filers claiming a child. Without parent IDs, "
        "child counts or reported parent status, every nondependent head "
        "or spouse counts, including another adult filing alone. Enter "
        "own_children_in_household for each parent at home, or the child's "
        "parent IDs. Beside a known parent, an unmarried adult who files alone "
        "doesn't count without such an entry, even if they are the child's second "
        "parent. "
        "A grandparent known only by a child count still counts as a parent. "
        "A child count or parent ID holds for later years until the same person "
        "has a newer one. A child count for a later month of the year counts from "
        "that month on, and for the months before only if the person has no "
        "earlier count. This yearly answer is the one for January, and "
        "ma_ccfa_is_parent_in_month has the one for each month. A new parent ID "
        "or reported status starts with a matching rise from an entered zero "
        "beside a known parent. Otherwise a first report can cover the year "
        "and a January or annual ID takes precedence. An is_parent entry "
        "holds for its own year only, and a person_id for every year. Beside "
        "others with a person_id, a parent ID can't name a person who has none."
    )
    reference = (
        # PDF pages 4-5, 13
        "https://www.mass.gov/doc/child-care-financial-assistance-regulations-606-cmr-1000/download#page=4",
        "https://www.mass.gov/doc/eecs-financial-assistance-policy-guide-february-1-2022/download#page=22",
        # PDF pages 19, 22
        "https://www.mass.gov/doc/eec-ccfa-2026-04-income-eligible-consolidated-policies-may-6-2026/download#page=19",
    )

    def formula(person, period, parameters):
        return counted_parents(person, period, period.start)
