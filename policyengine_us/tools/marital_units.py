"""Construct missing household marital units without replacing supplied data."""

import copy
import numbers

import numpy as np
from policyengine_core import periods

# The age below which is_child treats a person as a child.
_ADULT_AGE = 18


class _LeaveToCore(Exception):
    """Malformed input that the situation builder reports more clearly."""


class _Ambiguous(Exception):
    """Inputs that can't settle one static couple, so no one is paired."""


class _PairFromAges(tuple):
    """A couple that only the ages suggest. No input says that they are spouses."""


# Supplied role inputs that settle a tax unit without a couple.
_NO_PAIR = object()


def _is_true(value):
    # Core reads real, NumPy and numeric booleans; leave strings and other
    # values to its validation.
    return isinstance(value, (bool, np.bool_, numbers.Number)) and bool(value)


def _true_input_periods(entity, variable, default_period, require_constant=False):
    values = entity.get(variable, {})
    if not isinstance(values, dict):
        values = {default_period: values}
    supplied = {key: value for key, value in values.items() if value is not None}
    if require_constant and len({_is_true(value) for value in supplied.values()}) > 1:
        # Membership can't change between periods.
        raise _Ambiguous
    try:
        return {
            periods.period(key)
            for key, value in supplied.items()
            if key is not None and _is_true(value)
        }
    except ValueError as error:
        raise _LeaveToCore from error


def _periods_overlap(first, second):
    return any(a.contains(b) or b.contains(a) for a in first for b in second)


def _to_age_number(value, *, allow_bool=False):
    if isinstance(value, (bool, np.bool_)):
        return float(value) if allow_bool else None
    if isinstance(value, numbers.Number):
        return float(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            return None
        try:
            return float(stripped)
        except ValueError:
            from policyengine_core.tools import eval_expression

            try:
                evaluated = eval_expression(stripped)
            except Exception:
                return None
            if isinstance(evaluated, np.ndarray) and evaluated.ndim == 0:
                evaluated = evaluated.item()
            if isinstance(evaluated, (bool, np.bool_)):
                return None
            if isinstance(evaluated, numbers.Number):
                return float(evaluated)
            return None
    return None


def _is_minor(person, default_period):
    # The role formulas take adults from is_child, which a caller can supply.
    supplied = person.get("is_child")
    if supplied is not None:
        if not isinstance(supplied, dict):
            supplied = {default_period: supplied}
        non_null_child = [v for v in supplied.values() if v is not None]
        if non_null_child:
            return any(_is_true(value) for value in non_null_child)
    for variable in ("age", "monthly_age"):
        ages = person.get(variable)
        values = ages.values() if isinstance(ages, dict) else [ages]
        for value in values:
            age = _to_age_number(value)
            if age is not None and age < _ADULT_AGE:
                return True
    return False


def _membership(situation, plural, people):
    groups = situation.get(plural)
    if groups is None:
        return {name: None for name in people}
    # Core assigns unlisted people their own group, including when the
    # caller supplies an empty mapping rather than omitting the entity.
    result = {name: ("singleton", name) for name in people}
    listed = set()
    for name, group in groups.items():
        members = group.get("members", [])
        if not isinstance(members, list):
            members = [members]
        for member in members:
            if str(member) in listed:
                raise _LeaveToCore
            listed.add(str(member))
            result[str(member)] = ("supplied", name)
    return result


def _married_family_pair(members, people, situation, families, default_period):
    """The two adults of a married family in this tax unit and household.

    A family's explicit ``is_married`` input says its adults are married.
    Pair them when exactly two of its adults, neither an explicit dependent
    nor separated, share this tax unit and household; otherwise leave them
    as singletons. Ages are read only to set aside children.
    """
    supplied_families = situation.get("families") or {}
    adults = {}
    for name in members:
        family = families[name]
        if family is None or family[0] != "supplied":
            continue
        if not _true_input_periods(
            supplied_families[family[1]], "is_married", default_period, True
        ):
            continue
        person = people[name]
        if (
            _is_minor(person, default_period)
            or _true_input_periods(person, "is_tax_unit_dependent", default_period)
            or _true_input_periods(person, "is_separated", default_period)
        ):
            continue
        adults.setdefault(family[1], []).append(name)
    couples = [names for names in adults.values() if len(names) == 2]
    return couples[0] if len(couples) == 1 else None


def _explicitly_unmarried(pair, situation, families):
    """Whether both adults share a family whose is_married inputs are all false."""
    first, second = (families[name] for name in pair)
    if first is None or first != second or first[0] != "supplied":
        return False
    values = (situation.get("families") or {})[first[1]].get("is_married")
    if values is None:
        return False
    if not isinstance(values, dict):
        values = {None: values}
    supplied = [value for value in values.values() if value is not None]
    return bool(supplied) and not any(_is_true(value) for value in supplied)


def _fill_lived_apart(situation, default_period):
    """Carry each unit's last answer across years supplied by other units."""
    units = situation["marital_units"]
    if not isinstance(units, dict):
        return situation
    key = "marital_unit_lived_apart"
    histories = {}
    years = set()
    for name, unit in units.items():
        if not isinstance(unit, dict) or key not in unit:
            continue
        values = unit[key]
        if not isinstance(values, dict):
            values = {str(default_period): values}
        history = {}
        for date, value in values.items():
            try:
                period = periods.period(date)
            except (TypeError, ValueError):
                # Leave invalid periods to Core's input validation.
                continue
            if period.unit == "year" and period.size == 1 and value is not None:
                history[period.start.year] = value
        if history:
            histories[name] = values, history
            years.update(history)

    ordered_years = sorted(years)
    changes = {}
    for name, (values, history) in histories.items():
        previous = None
        missing = {}
        for year in ordered_years:
            if year in history:
                previous = history[year]
            elif (
                previous is not None and str(year) not in values and year not in values
            ):
                missing[str(year)] = previous
        if missing:
            changes[name] = {**units[name], key: {**values, **missing}}
    if not changes:
        return situation
    return {**situation, "marital_units": {**units, **changes}}


def infer_missing_marital_units(situation, default_period=None, system=None):
    """Pair likely couples when a situation omits marital units.

    Supplied membership, including an empty mapping, is authoritative, and
    datasets never reach this hook, so their marital units always stand.
    With no supplied membership, each tax unit and household pairs at most
    one couple, from the first of these that applies:

    1. an unambiguous pair of true ``is_tax_unit_head`` and
       ``is_tax_unit_spouse`` inputs for overlapping periods;
    2. the head and spouse of a complete ``tax_unit_role_input``, unless an
       ``is_tax_unit_head`` or ``is_tax_unit_spouse`` input disagrees: that
       input wins, as it does in the role variables;
    3. the two adults of a family whose explicit ``is_married`` input is
       true;
    4. otherwise, with the country ``system``, the head and spouse that
       ``is_tax_unit_head`` and ``is_tax_unit_spouse`` infer from age order
       when everyone has their own marital unit: the oldest adult, and the
       next-oldest adult who fails the qualifying child age test against
       them, with no couple when the head or that spouse is separated, a
       family says the two aren't married, or either has a false input for
       the role step 4 gives them. A tax unit whose ``filing_status`` input is JOINT
       skips the age test, since only a married couple files jointly (26 USC
       6013(a)). Otherwise exclude candidates with a false
       ``is_related_to_head_or_spouse`` input unless all candidates have it.

    Only married people file separately (26 USC 1(d)), so two people who
    each file the only separate returns in their household (``filing_status``
    input SEPARATE) are then paired, unless either is separated, a family
    says they aren't married, one is the other's parent by ``parent_1_id`` or
    ``parent_2_id``, or either is already in a couple. The filer is the
    return's head by step 2's inputs, or without entered roles its one true
    ``is_tax_unit_head`` input or only adult who isn't input as a dependent.
    If its entered roles are incomplete, only that head input names the filer.
    False is the default of ``cohabitating_spouses``, and some callers enter
    every default, so a false input alone doesn't separate them. Beside a true
    input on either return, it says that they lived apart in its own year,
    unless one of the returns says true for that year. The marital unit then
    gets a ``marital_unit_lived_apart`` input for each year that the returns
    name, because an input carries forward to later years. Filers in different
    households stay apart.

    Everyone else receives their own unit, without claiming that their
    marital status is known. Inputs that can't settle one static couple
    (several heads or spouses, a dependent also marked head or spouse beside a
    head and spouse pair, a tax_unit_role_input for only some of a tax unit's
    members, or role or is_married inputs that change between periods) leave
    everyone in that tax unit and household in their own unit, unless a head
    input names a separate filer. A
    filing_status input that changes between periods counts as no status.
    Calculated values are never read: step 4 reads the same inputs and
    parameters the role formulas read, including the defaults Core fills in for
    everyone once anyone supplies a variable for a year, so the units it builds
    agree with the inferred tax roles in the years the inputs are dated for. A
    calculation for another year, where the role formulas run again, can give
    roles the units don't match.
    A couple from step 4 that no JOINT return and no spouse input names has only its
    ages to go by. Its unit gets a true ``is_couple_inferred_from_ages`` input for
    those years.
    Core calls this hook on a private copy before building populations;
    malformed input is left to its validation.
    """
    if situation.get("marital_units") is not None:
        return _fill_lived_apart(situation, default_period)
    people = situation.get("people", {})
    # Leave malformed entity objects to the builder's standard validation.
    if not isinstance(people, dict) or any(
        not isinstance(person, dict) for person in people.values()
    ):
        return situation
    for plural in ("tax_units", "households", "families"):
        supplied = situation.get(plural)
        if supplied is not None and (
            not isinstance(supplied, dict)
            or any(not isinstance(group, dict) for group in supplied.values())
        ):
            return situation
    people = {str(name): person for name, person in people.items()}
    try:
        units = _infer_units(situation, people, default_period, system)
    except _LeaveToCore:
        return situation
    return _fill_lived_apart({**situation, "marital_units": units}, default_period)


def couples_by_household(simulation):
    """Each person's spouse by row, or -1, and whether only ages suggest it.

    One household's inputs can change the couple that
    infer_missing_marital_units finds in another, because Core fills an input
    for everybody once anyone supplies it. This looks at each household as if
    it were calculated alone. Returns None for datasets and for a situation with
    one household, whose marital units already show this.
    """
    from policyengine_us.tools.tax_unit_roles import complete_missing_tax_unit_roles

    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    if not situation or len(situation.get("households") or {}) < 2:
        return None
    default_period = getattr(simulation, "_ltss_builder_default_period", None)
    people = {str(name): person for name, person in situation["people"].items()}
    row = {name: index for index, name in enumerate(people)}
    partner = np.full(len(people), -1)
    from_ages = np.zeros(len(people), dtype=bool)
    homes = {}
    for name, home in _membership(situation, "households", people).items():
        homes.setdefault(home, []).append(name)
    for members in homes.values():
        alone = {"people": {name: copy.deepcopy(people[name]) for name in members}}
        for plural in ("households", "tax_units", "families", "marital_units"):
            groups = {}
            for key, group in (situation.get(plural) or {}).items():
                listed = np.atleast_1d(group.get("members", []))
                kept = [str(name) for name in listed if str(name) in alone["people"]]
                if kept:
                    groups[key] = {**group, "members": kept}
            if groups:
                alone[plural] = groups
        alone = complete_missing_tax_unit_roles(alone, default_period)
        alone = infer_missing_marital_units(
            alone, default_period, simulation.tax_benefit_system
        )
        for unit in (alone.get("marital_units") or {}).values():
            if len(unit["members"]) == 2:
                first, second = (row[name] for name in unit["members"])
                partner[first], partner[second] = second, first
                guessed = bool(unit.get("is_couple_inferred_from_ages"))
                from_ages[first] = from_ages[second] = guessed
    return partner, from_ages


_MAX_PAIRING_POINTS = 256


def _sample_dimension_indices(count, updates, max_steps):
    """Return representative step indices including endpoints and age boundaries."""
    if count <= max_steps:
        return list(range(count))
    chosen = {0, count - 1}
    for _, variable, _, values in updates:
        if variable in ("age", "monthly_age"):
            for threshold in (18, 19, 24):
                below = np.flatnonzero(values < threshold)
                above = np.flatnonzero(values >= threshold)
                if below.size:
                    chosen.add(int(below[0]))
                    chosen.add(int(below[-1]))
                if above.size:
                    chosen.add(int(above[0]))
                    chosen.add(int(above[-1]))
        else:
            false_idx = np.flatnonzero(values <= 0)
            true_idx = np.flatnonzero(values > 0)
            if false_idx.size:
                chosen.add(int(false_idx[0]))
                chosen.add(int(false_idx[-1]))
            if true_idx.size:
                chosen.add(int(true_idx[0]))
                chosen.add(int(true_idx[-1]))
    if len(chosen) < max_steps:
        for idx in np.linspace(0, count - 1, max_steps, dtype=int):
            chosen.add(int(idx))
    return sorted(chosen)


def _pairing_points(people, axes, default_period):
    """Yield people dicts across the sweep points that can affect pairing.

    Only axes for inputs that affect pairing matter; an age and a
    student flag swept together must change together. Copy the caller's
    dated inputs before updating them.
    """
    if not isinstance(axes, (list, tuple)):
        yield people
        return

    original_people = people
    people = people.copy()
    names = list(people)
    pairing_inputs = _FALLBACK_INPUTS + ("monthly_age",)
    has_group_marriage_axis = False
    dimensions = []
    for dimension in axes:
        if not isinstance(dimension, (list, tuple)) or not dimension:
            continue
        if not isinstance(dimension[0], dict):
            continue
        count = dimension[0].get("count")
        if (
            isinstance(count, bool)
            or not isinstance(count, numbers.Integral)
            or count < 1
        ):
            continue
        updates = []
        for axis in dimension:
            if not isinstance(axis, dict):
                continue
            variable = axis.get("name")
            date = axis.get("period") or default_period
            if variable in ("is_married", "filing_status"):
                if date is not None:
                    try:
                        periods.period(date)
                    except (ValueError, TypeError) as error:
                        raise _LeaveToCore from error
                has_group_marriage_axis = True
                continue
            if variable not in pairing_inputs:
                continue
            try:
                if (
                    variable != "monthly_age"
                    and date is not None
                    and periods.period(date).unit != periods.YEAR
                ):
                    # A sub-annual axis on a YEAR variable does not replace
                    # the annual value; skip only this axis.
                    continue
            except (ValueError, TypeError) as error:
                raise _LeaveToCore from error
            index = axis.get("index")
            if index is None:
                index = 0
            if (
                isinstance(index, bool)
                or not isinstance(index, numbers.Integral)
                or not 0 <= index < len(names)
            ):
                continue
            boolean = variable not in ("age", "monthly_age")
            start = _to_age_number(axis.get("min"), allow_bool=boolean)
            end = _to_age_number(axis.get("max"), allow_bool=boolean)
            if start is None or end is None:
                continue
            name = names[index]
            raw_inputs = people[name].get(variable, {})
            if not isinstance(raw_inputs, dict):
                inputs = {default_period: raw_inputs}
            else:
                inputs = dict(raw_inputs)
            try:
                key = _axis_period(variable, date)
                # Remove alternate spellings of the swept key only, leaving
                # unrelated periods untouched.
                if key is not None:
                    for existing_key in list(inputs):
                        if (
                            existing_key != key
                            and _axis_period(variable, existing_key) == key
                        ):
                            del inputs[existing_key]
            except (ValueError, TypeError) as error:
                raise _LeaveToCore from error
            people[name] = {**people[name], variable: inputs}
            values = np.linspace(start, end, int(count), dtype=np.float32)
            updates.append((name, variable, key, values))
        if updates:
            dimensions.append((int(count), updates))

    if has_group_marriage_axis:
        yield original_people
    if not dimensions:
        if not has_group_marriage_axis:
            yield people
        return

    # Bound the Cartesian product on large sweeps by sampling critical
    # breakpoints and endpoints per dimension.
    total_points = 1
    for count, _ in dimensions:
        total_points *= count
    if total_points > _MAX_PAIRING_POINTS:
        per_dim = max(4, int(round(_MAX_PAIRING_POINTS ** (1 / len(dimensions)))))
        dim_indices = [
            _sample_dimension_indices(count, updates, per_dim)
            for count, updates in dimensions
        ]
    else:
        dim_indices = [list(range(count)) for count, _ in dimensions]

    from itertools import product

    for point_indices in product(*dim_indices):
        for step_index, (_, updates) in zip(point_indices, dimensions):
            for name, variable, key, values in updates:
                people[name][variable][key] = values[step_index]
        yield people


def _axis_period(variable, key):
    if key is None:
        return None
    period = periods.period(key)
    return str(period) if variable == "monthly_age" else str(period.start.year)


def _infer_units(situation, people, default_period, system):
    points = _pairing_points(people, situation.get("axes"), default_period)
    units = _units_at_point(situation, next(points), default_period, system)
    # Membership is static. Keep a couple only if every point pairs them,
    # even when they exchange head and spouse roles.
    for point in points:
        if len(units) == len(people):
            break
        other = _units_at_point(situation, point, default_period, system)
        pairs = {frozenset(unit["members"]) for unit in other.values()}
        for unit in list(units.values()):
            members = unit["members"]
            if len(members) == 2 and frozenset(members) not in pairs:
                for name in members:
                    units[name] = {"members": [name]}
    return {name: units[name] for name in people if name in units}


def _units_at_point(situation, people, default_period, system):
    tax_units = _membership(situation, "tax_units", people)
    households = _membership(situation, "households", people)
    families = _membership(situation, "families", people)
    groups = {}
    tax_unit_members = {}
    for name in people:
        groups.setdefault((tax_units[name], households[name]), []).append(name)
        tax_unit_members.setdefault(tax_units[name], []).append(name)

    filled_years = _situation_input_years(people, default_period)
    units = {name: {"members": [name]} for name in people}
    for (tax_unit, _), members in groups.items():
        try:
            pair = _group_pair(
                members,
                tax_unit_members[tax_unit],
                people,
                situation,
                families,
                default_period,
                system,
                filled_years,
                joint=_filing_status(situation, tax_unit) == "JOINT",
            )
        except _Ambiguous:
            pair = None
        if pair is not None:
            _join(units, pair)
        if isinstance(pair, _PairFromAges):
            years = _fallback_years(tax_unit_members[tax_unit], people, default_period)
            units[pair[0]]["is_couple_inferred_from_ages"] = {
                str(year): True for year in years
            }
    for pair, lived_apart in _separate_filer_pairs(
        situation,
        people,
        tax_units,
        households,
        families,
        default_period,
    ):
        if all(units.get(name, {}).get("members") == [name] for name in pair):
            _join(units, pair)
            if lived_apart:
                units[pair[0]]["marital_unit_lived_apart"] = lived_apart
    return units


def _join(units, pair):
    first, second = pair
    units[first]["members"].append(second)
    del units[second]


def _filing_status(situation, tax_unit):
    """A supplied tax unit's filing_status input, if one status in every period.

    A status that changes between periods counts as no status. A change from
    JOINT to SEPARATE doesn't say a couple split, so it leaves the steps that
    don't read the status to settle the couple.
    """
    if tax_unit is None or tax_unit[0] != "supplied":
        return None
    values = situation["tax_units"][tax_unit[1]].get("filing_status")
    if not isinstance(values, dict):
        values = {None: values}
    statuses = {_enum_name(value) for value in values.values() if value is not None}
    return statuses.pop() if len(statuses) == 1 else None


def _separate_filer_pairs(
    situation,
    people,
    tax_units,
    households,
    families,
    default_period,
):
    """The two separate filers of each household that has exactly two.

    _separate_filer finds each filer. A unit with no clear filer still counts
    toward its household's separate returns, so it blocks a pairing there
    instead of letting two other filers pair. Two filers stay apart when an
    input says they aren't a couple. Each pair comes with its
    marital_unit_lived_apart inputs, if the returns give any.
    """
    filers = {}
    for tax_unit in {value for value in tax_units.values() if value is not None}:
        if _filing_status(situation, tax_unit) != "SEPARATE":
            continue
        members = [name for name in people if tax_units[name] == tax_unit]
        filer = _separate_filer(members, people, default_period)
        homes = {households[name] for name in ([filer] if filer else members)}
        for household in homes:
            filers.setdefault(household, []).append(filer)
    pairs = []
    for names in filers.values():
        if len(names) != 2 or None in names:
            continue
        pair = tuple(sorted(names, key=list(people).index))
        if any(
            _true_input_periods(people[name], "is_separated", default_period)
            for name in pair
        ):
            continue
        if _explicitly_unmarried(pair, situation, families) or _is_parent_and_child(
            pair, people
        ):
            continue
        cohabitation = [
            (start.year if start is not None else None, _is_true(value))
            for name in pair
            for start, value in _dated_values(
                situation["tax_units"][tax_units[name][1]],
                "cohabitating_spouses",
                default_period,
            )
        ]
        together_years = {year for year, together in cohabitation if together}
        # False is also the default, so it counts only beside a true input.
        apart_years = {
            year
            for year, together in cohabitation
            if together_years and not together and year is not None
        } - together_years
        lived_apart = {}
        if apart_years:
            named_years = apart_years | (together_years - {None})
            lived_apart = {
                str(year): year in apart_years for year in sorted(named_years)
            }
        pairs.append((pair, lived_apart))
    return pairs


def _input_values(entity, variable):
    """The values supplied for a variable in any period, without blanks."""
    values = entity.get(variable)
    if not isinstance(values, dict):
        values = {None: values}
    return [value for value in values.values() if value is not None]


def _is_parent_and_child(pair, people):
    """Whether either person's parent_1_id or parent_2_id names the other.

    Reads inputs the way the parent-link formulas read arrays: 0 is an unknown
    parent, and a person_id that no one supplies is the person's position.
    """

    def ids(name, *variables):
        supplied = {
            _to_age_number(value)
            for variable in variables
            for value in _input_values(people[name], variable)
        }
        return supplied - {None, 0}

    if any(_input_values(person, "person_id") for person in people.values()):
        person_ids = {name: ids(name, "person_id") for name in pair}
    else:
        positions = list(people)
        person_ids = {name: {positions.index(name)} - {0} for name in pair}
    first, second = pair
    return any(
        ids(child, "parent_1_id", "parent_2_id") & person_ids[parent]
        for child, parent in ((first, second), (second, first))
    )


def _separate_filer(members, people, default_period):
    """The person who files a SEPARATE tax unit's return, if the inputs say.

    With complete entered roles, that is the unit's head by
    _entered_head_and_spouse. Otherwise it is the one true is_tax_unit_head
    input, or else, when no roles are entered, the only adult who isn't input
    as a dependent.
    """
    heads = list(_true_role_inputs(members, people, "is_tax_unit_head", default_period))
    try:
        entered = _entered_head_and_spouse(members, people, default_period)
    except _Ambiguous:
        # Entered roles that can't settle the filer don't displace a head
        # input, and don't leave the filer to be guessed from ages.
        return heads[0] if len(heads) == 1 else None
    if entered is not None:
        head, spouse = entered
        # A return that names a spouse already says who the filer's spouse
        # is, even one in another household. A head also input as a dependent
        # isn't a clear filer.
        if (
            head is None
            or spouse is not None
            or _true_input_periods(
                people[head], "is_tax_unit_dependent", default_period
            )
        ):
            return None
        return head
    adults = [
        name
        for name in members
        if not _is_minor(people[name], default_period)
        and not _true_input_periods(
            people[name], "is_tax_unit_dependent", default_period
        )
    ]
    candidates = heads or adults
    return candidates[0] if len(candidates) == 1 else None


def _group_pair(
    members,
    unit_members,
    people,
    situation,
    families,
    default_period,
    system,
    filled_years,
    joint=False,
):
    """The couple, if any, among the members of one tax unit and household."""
    heads = _true_role_inputs(members, people, "is_tax_unit_head", default_period)
    spouses = _true_role_inputs(members, people, "is_tax_unit_spouse", default_period)
    if heads and spouses:
        pair = _explicit_role_pair(heads, spouses, people, default_period)
        return None if pair is _NO_PAIR else pair
    # The role variables need a role for everyone in the tax unit, which can
    # span households.
    entered = _entered_head_and_spouse(unit_members, people, default_period)
    if entered is not None:
        # Only a couple who share this household share a marital unit. A
        # missing head or spouse is None, which is never a member.
        return entered if set(entered) <= set(members) else None
    pair = _married_family_pair(
        members,
        people,
        situation,
        families,
        default_period,
    )
    if pair is not None or system is None:
        return pair
    # The role formulas rank the whole tax unit, which can span households.
    heads = _true_role_inputs(unit_members, people, "is_tax_unit_head", default_period)
    spouses = _true_role_inputs(
        unit_members, people, "is_tax_unit_spouse", default_period
    )
    if len(heads) > 1 or len(spouses) > 1:
        return None
    # A one-sided role input that changes between periods can't fix a
    # static couple either.
    for name in heads:
        _true_input_periods(people[name], "is_tax_unit_head", default_period, True)
    for name in spouses:
        _true_input_periods(people[name], "is_tax_unit_spouse", default_period, True)
    pair = _tax_fallback_pair(
        unit_members,
        people,
        default_period,
        system,
        filled_years,
        head=next(iter(heads), None),
        spouse=next(iter(spouses), None),
        # Only a married couple files jointly (26 USC 6013(a)), so a JOINT
        # input pairs the head with the next adult whatever the age test says.
        age_test=not joint,
    )
    # Only a couple who share this household share a marital unit.
    if pair is None or not set(pair) <= set(members):
        return None
    if _explicitly_unmarried(pair, situation, families):
        return None
    return pair if joint or spouses else _PairFromAges(pair)


def _true_role_inputs(members, people, variable, default_period):
    return {
        name: dates
        for name in members
        if (dates := _true_input_periods(people[name], variable, default_period))
    }


def _explicit_role_pair(heads, spouses, people, default_period):
    if len(heads) != 1 or len(spouses) != 1 or heads.keys() == spouses.keys():
        raise _Ambiguous
    head = next(iter(heads))
    spouse = next(iter(spouses))
    if not _periods_overlap(heads[head], spouses[spouse]):
        return _NO_PAIR
    _true_input_periods(people[head], "is_tax_unit_head", default_period, True)
    _true_input_periods(people[spouse], "is_tax_unit_spouse", default_period, True)
    for name in (head, spouse):
        if _true_input_periods(people[name], "is_tax_unit_dependent", default_period):
            raise _Ambiguous
    if any(
        _true_input_periods(people[name], "is_separated", default_period)
        for name in (head, spouse)
    ):
        return _NO_PAIR
    return head, spouse


def _enum_name(value):
    # Enum inputs arrive as names ("HEAD"), values ("Head") or members.
    return str(getattr(value, "name", value)).split(".")[-1].upper()


# TaxUnitRole's members in order. Core reads a numeric enum input as a position.
_ROLE_NAMES = ("UNSPECIFIED", "HEAD", "SPOUSE", "DEPENDENT")


def _role_name(value):
    if isinstance(value, numbers.Number) and value in range(len(_ROLE_NAMES)):
        return _ROLE_NAMES[int(value)]
    return _enum_name(value)


def _supplied_roles(unit_members, people):
    """Each member's tax_unit_role_input, or None if no one has one.

    is_tax_unit_head and is_tax_unit_spouse use tax_unit_role_input only when
    every member of the unit supplies one. When either is calculated, a
    partial set, or one without exactly one HEAD and at most one SPOUSE, is an
    error, so it is ambiguous here.
    """
    roles = {}
    for name in unit_members:
        values = people[name].get("tax_unit_role_input")
        if values is None:
            continue
        if not isinstance(values, dict):
            values = {None: values}
        supplied = {
            _role_name(value)
            for value in values.values()
            if value is not None and _role_name(value) != "UNSPECIFIED"
        }
        if len(supplied) > 1:
            raise _Ambiguous
        if supplied:
            roles[name] = supplied.pop()
    if not roles:
        return None
    named = list(roles.values())
    if (
        len(roles) < len(unit_members)
        or named.count("HEAD") != 1
        or named.count("SPOUSE") > 1
    ):
        raise _Ambiguous
    return roles


def _entered_head_and_spouse(unit_members, people, default_period):
    """The head and spouse of a tax unit with entered roles, or None without.

    Either can be None. An is_tax_unit_head or is_tax_unit_spouse input wins
    over tax_unit_role_input, as in those variables: a true one names the head
    or spouse, a false one takes the role from the person tax_unit_role_input
    gives it to, and a head can't also be the spouse. Unlike those variables,
    this doesn't read the false that Core fills in for everyone else once
    anyone supplies such an input. So a role input on one return doesn't undo
    a couple the entered roles name, though the variables then give other
    returns no head.
    """
    roles = _supplied_roles(unit_members, people)
    if roles is None:
        return None

    def holder(variable, role):
        named = list(_true_role_inputs(unit_members, people, variable, default_period))
        if len(named) > 1:
            raise _Ambiguous
        if named:
            _true_input_periods(people[named[0]], variable, default_period, True)
            return named[0]
        for name in unit_members:
            if roles[name] == role and not _input_is_false(people[name], variable):
                return name
        return None

    head = holder("is_tax_unit_head", "HEAD")
    spouse = holder("is_tax_unit_spouse", "SPOUSE")
    return head, None if spouse == head else spouse


def _input_is_false(person, variable):
    """Whether a person's inputs of a variable are all false."""
    values = person.get(variable)
    if not isinstance(values, dict):
        values = {None: values}
    supplied = [value for value in values.values() if value is not None]
    return bool(supplied) and not any(_is_true(value) for value in supplied)


# Inputs the role formulas read for the age-order fallback.
_FALLBACK_INPUTS = (
    "age",
    "is_child",
    "is_tax_unit_head",
    "is_tax_unit_spouse",
    "is_tax_unit_dependent",
    "is_separated",
    "is_full_time_student",
    "is_full_time_college_student",
    "is_in_k12_school",
    "is_in_secondary_school",
    "is_permanently_and_totally_disabled",
    "is_related_to_head_or_spouse",
)


def _dated_values(person, variable, default_period):
    """A person's supplied values of an input as (start, value), oldest first.

    An undated value with no default period has no start and applies to
    every year.
    """
    values = person.get(variable)
    if values is None:
        return []
    if not isinstance(values, dict):
        values = {default_period: values}
    undated = []
    dated = []
    for key, value in values.items():
        if value is None:
            continue
        if key is None:
            undated.append((None, value))
            continue
        try:
            start = periods.period(key).start
        except ValueError as error:
            raise _LeaveToCore from error
        dated.append((start, value))
    return undated + sorted(dated, key=lambda item: item[0])


def _fallback_years(members, people, default_period):
    """The years the inputs name, or the default period's year if none do.

    An undated input lands in the default period, so it names that year. The
    default period alone doesn't: Simulation's default input year can differ
    from the year a payload's inputs are dated for. Nor does a relationship
    input: in a year without ages, defaults would settle the couple.
    """
    years = set()
    for name in members:
        for variable in _FALLBACK_INPUTS + ("monthly_age",):
            if variable == "is_related_to_head_or_spouse":
                continue
            for start, _ in _dated_values(people[name], variable, default_period):
                if start is not None:
                    years.add(start.year)
    if not years and default_period is not None:
        try:
            years.add(periods.period(default_period).start.year)
        except ValueError as error:
            raise _LeaveToCore from error
    return sorted(years)


def _situation_input_years(people, default_period):
    """For each fallback input, the years anyone in the situation supplies it."""
    return {
        variable: {
            start.year
            for person in people.values()
            for start, _ in _dated_values(person, variable, default_period)
            if start is not None
        }
        for variable in _FALLBACK_INPUTS
    }


def _value_in_year(person, variable, year, default_period, default, carries):
    """The input value the year's calculation reads.

    Core carries an input of a variable without a formula forward to later
    years; a variable with a formula computes years without an input. A year
    before a person's first input of a variable reads that first input, so a
    person dated only in later years keeps their own values, not defaults.
    """
    dated = _dated_values(person, variable, default_period)
    value = default
    found = False
    for start, supplied in dated:
        if start is None or start.year == year or (carries and start.year < year):
            value = supplied
            found = True
    if not found:
        later = [supplied for start, supplied in dated if start.year > year]
        if later:
            value = later[0]
    return value


def _tax_fallback_pair(
    members,
    people,
    default_period,
    system,
    filled_years,
    head,
    spouse,
    age_test,
):
    """The couple is_tax_unit_head and is_tax_unit_spouse infer from age order.

    A pairing that changes between years can't be one static membership, so
    the unit pairs no one unless every year's inputs give the same couple.
    """
    years = _fallback_years(members, people, default_period)
    if not years:
        # No year to read the dependent age limits for.
        return None
    pairs = {
        _fallback_pair_in_year(
            members,
            people,
            year,
            default_period,
            system,
            filled_years,
            head,
            spouse,
            age_test,
        )
        for year in years
    }
    return pairs.pop() if len(pairs) == 1 else None


def _oldest(names, ages):
    # Ties go to the person listed first.
    return max(names, key=lambda name: ages[name]) if names else None


def _fallback_pair_in_year(
    members,
    people,
    year,
    default_period,
    system,
    filled_years,
    head,
    spouse,
    age_test,
):
    def value(name, variable, default=False):
        own = _dated_values(people[name], variable, default_period)
        if year in filled_years[variable] and not any(
            start is None or start.year == year for start, _ in own
        ):
            # Once anyone in the situation supplies a variable for the year,
            # Core fills it for everyone else with its default, and its
            # formula doesn't run.
            return system.get_variable(variable).default_value
        carries = not system.get_variable(variable).formulas
        return _value_in_year(
            people[name], variable, year, default_period, default, carries
        )

    ages = {}
    age_intervals = {}
    for name in members:
        own_age = _dated_values(people[name], "age", default_period)
        has_own_age = any(start is None or start.year == year for start, _ in own_age)
        if not has_own_age:
            monthly = [
                age
                for start, raw in _dated_values(
                    people[name], "monthly_age", default_period
                )
                if (start is None or start.year == year)
                and (age := _to_age_number(raw)) is not None
            ]
            if monthly:
                lo_age, hi_age = min(monthly), max(monthly)
                ages[name] = lo_age
                age_intervals[name] = (lo_age, hi_age)
                continue
        age = _to_age_number(
            value(name, "age", system.get_variable("age").default_value)
        )
        if age is None:
            raise _LeaveToCore
        ages[name] = age
        age_intervals[name] = (age, age)

    def input_is_false(name, variable):
        supplied = value(name, variable, None)
        return supplied is not None and not _is_true(supplied)

    # The qualifying child age test (26 USC 152(c)(3)), as is_tax_unit_spouse
    # applies it to adults outside the head's marital unit. Under a reform,
    # Core passes the reformed system, so these are the reform's age limits.
    limits = system.parameters(f"{year}-01-01").gov.irs.dependent.ineligible_age

    def _pair_for_ages(point_ages):
        def is_adult(name):
            # head_or_spouse_candidates reads is_child, whose formula is this age
            # test unless a caller supplies it.
            child = value(name, "is_child", None)
            if child is None:
                return point_ages[name] >= _ADULT_AGE
            return not _is_true(child)

        # head_or_spouse_candidates: adults, skipping input dependents unless
        # every adult is one.
        adults = [name for name in members if is_adult(name)]
        candidates = [
            name
            for name in adults
            if not _is_true(value(name, "is_tax_unit_dependent"))
        ] or adults
        # As in head_or_spouse_candidates. Only a couple files jointly, so with
        # a JOINT return (no age test) everybody stays a candidate.
        if age_test:
            candidates = [
                name
                for name in candidates
                if _is_true(value(name, "is_related_to_head_or_spouse", True))
            ] or candidates

        p_head = head
        p_spouse = spouse
        if p_head is None:
            p_head = _oldest(
                [name for name in candidates if name != p_spouse], point_ages
            )
            # A false is_tax_unit_head input leaves the formula's head without
            # the role, so the roles have no couple.
            if p_head is None or input_is_false(p_head, "is_tax_unit_head"):
                return None
        if p_spouse is not None:
            return p_head, p_spouse

        def meets_age_test(name):
            if not age_test:
                return False
            student = value(name, "is_full_time_student", None)
            if student is None:
                # is_full_time_student's formula: college, K-12 or secondary
                # school enrolment.
                student = (
                    _is_true(value(name, "is_full_time_college_student"))
                    or _is_true(value(name, "is_in_k12_school"))
                    or _is_true(value(name, "is_in_secondary_school"))
                )
            limit = limits.student if _is_true(student) else limits.non_student
            return (
                point_ages[name] < limit and point_ages[name] < point_ages[p_head]
            ) or _is_true(value(name, "is_permanently_and_totally_disabled"))

        p_spouse = _oldest(
            [
                name
                for name in candidates
                if name != p_head and not meets_age_test(name)
            ],
            point_ages,
        )
        # Likewise a false is_tax_unit_spouse input on the formula's spouse.
        if p_spouse is None or input_is_false(p_spouse, "is_tax_unit_spouse"):
            return None
        # is_tax_unit_spouse picks its spouse before checking separation, then
        # drops that spouse when the head or the spouse is separated, without
        # promoting another adult (26 USC 7703(a)(2)). Another member's
        # separation doesn't matter.
        if any(_is_true(value(name, "is_separated")) for name in (p_head, p_spouse)):
            return None
        return p_head, p_spouse

    swept_names = [
        name for name in members if age_intervals[name][0] < age_intervals[name][1]
    ]
    if not swept_names:
        return _pair_for_ages(ages)

    # Without an annual age, several months can give a range of ages.
    # If any swept age interval changes who is paired (e.g. adult/minor status,
    # qualifying-child threshold, or adult age ordering among candidates),
    # no single static marital unit fits all cells -> raise _Ambiguous.
    from itertools import product

    if len(swept_names) > 4:
        raise _Ambiguous
    critical_thresholds = (
        [
            float(_ADULT_AGE),
            float(limits.non_student),
            float(limits.student),
        ]
        + [age_intervals[n][0] for n in members]
        + [age_intervals[n][1] for n in members]
    )
    sample_lists = []
    for name in swept_names:
        lo, hi = age_intervals[name]
        cuts = sorted({lo, hi} | {c for c in critical_thresholds if lo < c < hi})
        pts = list(cuts)
        for a, b in zip(cuts, cuts[1:]):
            pts.append((a + b) / 2.0)
        sample_lists.append(pts)

    observed_sets = set()
    first_pair = None
    for combo in product(*sample_lists):
        point_ages = dict(ages)
        for name, val in zip(swept_names, combo):
            point_ages[name] = val
        p_res = _pair_for_ages(point_ages)
        p_key = None if p_res is None else frozenset(p_res)
        observed_sets.add(p_key)
        if len(observed_sets) > 1:
            raise _Ambiguous
        if first_pair is None:
            first_pair = p_res
    return first_pair
