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


def complete_missing_tax_unit_roles(situation, default_period=None):
    """Restore a lone head and minor dependents only in years with partial flags."""
    if not isinstance(situation, dict):
        return situation
    for key in ("people", "tax_units"):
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
            additions = {}
            for members in units.values():
                for name, variable in _missing_roles(
                    members, inputs, adults, years, year
                ):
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


def _missing_roles(members, inputs, adults, years, year):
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
        if _HEAD not in inputs[adult] and not _is_true(inputs[adult].get(_SPOUSE)):
            heads.add(adult)
            yield adult, _HEAD
            if _is_true(inputs[adult].get(_DEPENDENT)):
                yield adult, "inferred_tax_unit_head"

    if year not in years[_DEPENDENT]:
        return
    # A potential recipient has none of these three traits, so the filer
    # must be a different member.
    if not (
        grown
        or heads
        or any(
            _DEPENDENT in inputs[name] and not _is_true(inputs[name][_DEPENDENT])
            for name in members
        )
    ):
        return
    for name in members:
        if (
            adults[name] is False
            and name not in assigned
            and name not in heads
            and _DEPENDENT not in inputs[name]
            and not _is_true(inputs[name].get(_SPOUSE))
        ):
            yield name, _DEPENDENT
