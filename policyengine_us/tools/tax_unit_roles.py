"""Complete unambiguous tax roles before Core defaults missing inputs."""

from .marital_units import (
    _ADULT_AGE,
    _LeaveToCore,
    _dated_values,
    _enum_name,
    _is_true,
    _membership,
    _to_age_number,
    _value_in_year,
)

_HEAD = "is_tax_unit_head"
_SPOUSE = "is_tax_unit_spouse"
_DEPENDENT = "is_tax_unit_dependent"
_ROLE = "tax_unit_role_input"
_INPUTS = (_HEAD, _SPOUSE, _DEPENDENT, _ROLE, "age", "monthly_age", "is_child")
_PAY = (
    "employment_income",
    "employment_income_before_lsr",
    "self_employment_income",
    "self_employment_income_before_lsr",
    "sstb_self_employment_income",
    "sstb_self_employment_income_before_lsr",
    "farm_operations_income",
)


def complete_missing_tax_unit_roles(situation, default_period=None):
    """Restore a lone head and minor dependents only in years with partial flags."""
    if not isinstance(situation, dict):
        return situation
    for key in ("people", "tax_units", "households", "marital_units"):
        groups = situation.get(key, {})
        if not isinstance(groups, dict) or any(
            not isinstance(group, dict) for group in groups.values()
        ):
            return situation
    axes = situation.get("axes") or []
    if not isinstance(axes, (list, tuple)) or any(
        not isinstance(dimension, (list, tuple))
        or any(
            not isinstance(axis, dict) or axis.get("name") in _INPUTS
            for axis in dimension
        )
        for dimension in axes
    ):
        return situation

    people = situation.get("people", {})
    try:
        years = {
            variable: {
                start.year
                for person in people.values()
                for start, _ in _dated_values(person, variable, default_period)
                if start is not None
            }
            for variable in (_HEAD, _DEPENDENT)
        }
        if not any(years.values()):
            return situation
        membership = _membership(situation, "tax_units", people)
        units = {}
        for name in people:
            units.setdefault(membership[name], []).append(name)
        homes = _membership(situation, "households", people)
        pairs = _membership(situation, "marital_units", people)
        partners = list(pairs.values())
        swept = {
            axis.get("index") or 0
            for dimension in axes
            for axis in dimension
            if axis.get("name") in _PAY
        }

        changed = {}
        for year in years[_HEAD] | years[_DEPENDENT]:
            inputs = {
                name: {
                    variable: value
                    for variable in _INPUTS
                    for start, value in _dated_values(person, variable, default_period)
                    if start is None or start.year == year
                }
                for name, person in people.items()
            }
            supplied = set().union(*(row.keys() for row in inputs.values()))
            adults = {
                name: _adult(person, inputs[name], supplied, year, default_period)
                for name, person in people.items()
            }
            earners = {
                name
                for index, (name, person) in enumerate(people.items())
                if index in swept
                or _has_pay(person, year, default_period, minor=adults[name] is False)
            }
            # Homes of a couple whose head and spouse are both entered.
            couple_homes = {
                homes[name]
                for members in units.values()
                if any(_is_true(inputs[member].get(_HEAD)) for member in members)
                for name in members
                if _is_true(inputs[name].get(_SPOUSE))
            }
            # One entered status makes Core store single for every other unit.
            status_entered = any(
                start is None or start.year == year
                for entries in situation.get("tax_units", {}).values()
                for start, _ in _dated_values(entries, "filing_status", default_period)
            )
            additions = {}
            for unit, members in units.items():
                # An adult without pay may be the couple's relative.
                if (
                    len(members) == 1
                    and members[0] not in earners
                    and homes[members[0]] in couple_homes
                ):
                    continue
                # Spouses on one return are nobody's dependents, and neither
                # is the only filer (26 USC 152(b)(2)).
                married = {
                    name
                    for name in members
                    for partner in members
                    if name != partner
                    and pairs[name] == pairs[partner] is not None
                    and partners.count(pairs[name]) == 2
                }
                adult_count = sum(bool(adults[name]) for name in members)
                filers = [
                    name
                    for name in members
                    if adults[name] and not _is_true(inputs[name].get(_DEPENDENT))
                ]
                minors = [
                    name
                    for name in members
                    if adults[name] is False
                    and not {_HEAD, _SPOUSE, _DEPENDENT}.intersection(inputs[name])
                    and _enum_name(inputs[name].get(_ROLE, "UNSPECIFIED"))
                    == "UNSPECIFIED"
                ]
                entries = (
                    situation["tax_units"][unit[1]]
                    if unit and unit[0] == "supplied"
                    else {}
                )
                statuses = {
                    _enum_name(value)
                    for start, value in _dated_values(
                        entries, "filing_status", default_period
                    )
                    if start is None or start.year == year
                }
                joint = "JOINT" in statuses
                if joint and adult_count < min(2, len(members)):
                    married.update(members)
                elif (
                    len(filers) == len(minors) == 1
                    and pairs[filers[0]] is None
                    # Ages 16 and 17 limit this guess. This is not a legal cutoff.
                    and _to_age_number(inputs[minors[0]].get("age")) in (16, 17)
                    and all(
                        _is_true(inputs[other].get(_DEPENDENT))
                        for other in members
                        if other not in (filers[0], minors[0])
                    )
                    and not _is_parent(
                        people[filers[0]], people[minors[0]], year, default_period
                    )
                    and (
                        joint
                        or (
                            not status_entered
                            and year in years[_HEAD]
                            and _HEAD not in inputs[filers[0]]
                            # One spouse entry makes Core store false for the
                            # rest, so this return would have no filer.
                            and _SPOUSE not in supplied
                            and _is_true(
                                _value_in_year(
                                    entries,
                                    "cohabitating_spouses",
                                    year,
                                    default_period,
                                    False,
                                    True,
                                )
                            )
                            and not any(
                                membership[other] != unit
                                and homes[other] == homes[filers[0]]
                                for other in people
                            )
                        )
                    )
                ):
                    married.update((filers[0], minors[0]))
                for name, variable in _missing_roles(
                    members, inputs, adults, years, year, earners, married
                ):
                    if variable == _DEPENDENT and _ruled_out(
                        people[name], year, default_period
                    ):
                        continue
                    additions.setdefault(variable, {})[name] = True

            for variable, flags in additions.items():
                # Core loads monthly keys first. A new annual array would
                # otherwise overwrite those people's flags with false.
                for name, row in inputs.items():
                    if variable not in row:
                        continue
                    original = people[name][variable]
                    if isinstance(original, dict):
                        if (
                            original.get(str(year)) is not None
                            or original.get(year) is not None
                        ):
                            continue
                    elif str(default_period) == str(year):
                        continue
                    flags[name] = row[variable]
                for name, flag in flags.items():
                    person = changed.setdefault(name, people[name].copy())
                    values = person.get(variable, {})
                    if not isinstance(values, dict):
                        values = {default_period: values} if values is not None else {}
                    person[variable] = {**values, str(year): flag}
    except _LeaveToCore:
        return situation
    if not changed:
        return situation
    return {**situation, "people": {**people, **changed}}


def _adult(person, row, supplied, year, default_period):
    """Read the same year-wide defaults as marital inference."""

    def value(variable, default, carries=False):
        if variable in supplied:
            return row.get(variable, default)
        return _value_in_year(person, variable, year, default_period, default, carries)

    if "is_child" in supplied:
        return not _is_true(row.get("is_child", False))
    child = value("is_child", None)
    if child is not None:
        return not _is_true(child)
    if "age" not in row and "monthly_age" in row:
        months = {
            start.month: _to_age_number(raw)
            for start, raw in _dated_values(person, "monthly_age", default_period)
            if start is not None and start.year == year
        }
        if len(months) != 12 or None in months.values():
            return None
        sides = {age >= _ADULT_AGE for age in months.values()}
        return sides.pop() if len(sides) == 1 else None
    age = _to_age_number(value("age", 40, carries=True))
    if age is None:
        raise _LeaveToCore
    return age >= _ADULT_AGE


def _has_pay(person, year, default_period, *, minor):
    """Only for minors can a later zero end earlier pay for role completion."""
    for variable in _PAY:
        latest = None
        for start, value in reversed(_dated_values(person, variable, default_period)):
            entered = start.year if start else year
            if entered > year:
                continue
            if minor and latest is not None and entered != latest:
                break
            latest = entered
            if _to_age_number(value) != 0:
                return True
    return False


def _is_parent(adult, child, year, default_period):
    """Whether a parent ID entered for the child names the adult."""

    def number(person, variable):
        return _to_age_number(
            _value_in_year(person, variable, year, default_period, 0, True)
        )

    # An ID of 0 is unknown.
    adult_id = number(adult, "person_id")
    return bool(adult_id) and adult_id in (
        number(child, "parent_1_id"),
        number(child, "parent_2_id"),
    )


def _ruled_out(person, year, default_period):
    """Apply only explicit exclusions under 26 USC 152(c), (d) and (e)."""

    def flag(variable, default=False):
        return _is_true(
            _value_in_year(person, variable, year, default_period, default, True)
        )

    resident = flag("eitc_child_lived_with_taxpayer_more_than_half_year", True)
    if not resident and flag("claimed_as_dependent_on_another_return"):
        return True
    if flag("is_related_to_head_or_spouse", True):
        return False
    if not resident or not flag("lived_with_tax_filer_all_year", True):
        return True
    # The share has a formula, so only an entry this year counts.
    share = 0
    for start, value in _dated_values(
        person, "share_of_care_and_support_costs_paid_by_tax_filer", default_period
    ):
        if start is None or start.year == year:
            share = _to_age_number(value)
    return (
        share is not None
        and 0 < share <= 0.5
        and not flag("is_claimed_under_multiple_support_agreement")
    )


def _missing_roles(members, inputs, adults, years, year, earners, married):
    """Yield only positive flags. An explicit false settles just its own role."""
    assigned = {
        name
        for name in members
        if _enum_name(inputs[name].get(_ROLE, "UNSPECIFIED")) != "UNSPECIFIED"
    }
    heads = {name for name in members if _is_true(inputs[name].get(_HEAD))}
    grown = [name for name in members if adults[name]]
    if year in years[_HEAD] and len(grown) == 1 and not heads and not assigned:
        adult = grown[0]
        if (
            adult not in married
            and _HEAD not in inputs[adult]
            and not _is_true(inputs[adult].get(_SPOUSE))
        ):
            heads.add(adult)
            yield adult, _HEAD
            if _is_true(inputs[adult].get(_DEPENDENT)):
                yield adult, "inferred_tax_unit_head"

    if year not in years[_DEPENDENT]:
        return
    # A potential recipient has none of these three traits, so the filer
    # must be a different member. A dependent can't be the filer.
    if not any(
        (adults[name] or name in heads or _DEPENDENT in inputs[name])
        and not _is_true(inputs[name].get(_DEPENDENT))
        for name in members
    ):
        return
    # A minor with pay may file, unless they are neither head nor spouse.
    may_file = married | {
        name for name in earners if not {_HEAD, _SPOUSE} <= inputs[name].keys()
    }
    for name in members:
        if (
            adults[name] is False
            and name not in assigned
            and name not in heads
            and name not in may_file
            and _DEPENDENT not in inputs[name]
            and not _is_true(inputs[name].get(_SPOUSE))
        ):
            yield name, _DEPENDENT
