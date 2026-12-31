"""Complete unambiguous tax roles before Core defaults missing inputs."""

from .marital_units import (
    _ADULT_AGE,
    _Ambiguous,
    _LeaveToCore,
    _dated_values,
    _enum_name,
    _is_true,
    _membership,
    _supplied_roles,
    _to_age_number,
    _value_in_year,
)

_HEAD = "is_tax_unit_head"
_SPOUSE = "is_tax_unit_spouse"
_DEPENDENT = "is_tax_unit_dependent"
_ROLE = "tax_unit_role_input"
_ROLE_FLAGS = {"HEAD": _HEAD, "SPOUSE": _SPOUSE, "DEPENDENT": _DEPENDENT}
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
    """Complete declared roles and unambiguous gaps in existing flag arrays."""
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
            for variable in (_HEAD, _SPOUSE, _DEPENDENT)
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
        for year in set().union(*years.values()):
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
            additions = {}
            for unit, members in units.items():
                if unit is not None and unit[0] == "supplied":
                    try:
                        roles = _supplied_roles(members, inputs)
                    except _Ambiguous:
                        # Leave partial or malformed lists to tax_unit_roles_supplied.
                        roles = None
                    if roles and all(role in _ROLE_FLAGS for role in roles.values()):
                        # A return has one head and one spouse. A true flag of
                        # another member names them before the roles do.
                        named = {
                            flag
                            for flag in (_HEAD, _SPOUSE)
                            if any(_is_true(inputs[name].get(flag)) for name in members)
                        }
                        for name, role in roles.items():
                            flag = _ROLE_FLAGS[role]
                            if (
                                year in years[flag]
                                and flag not in inputs[name]
                                and flag not in named
                            ):
                                additions.setdefault(flag, {})[name] = True
                        continue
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
                if adult_count < min(2, len(members)) and _files_jointly(
                    situation, unit, year, default_period
                ):
                    married.update(members)
                # A joint return with fewer than two adults who aren't dependents
                # may have a spouse under 18 without an entry. Ended pay counts.
                filers = sum(
                    bool(adults[name]) and not _is_true(inputs[name].get(_DEPENDENT))
                    for name in members
                )
                if filers < 2 and _files_jointly(situation, unit, year, default_period):
                    earners.update(
                        name
                        for name in members
                        if _has_pay(people[name], year, default_period)
                    )
                # Two spouses fill both places of a filer, so a related person
                # on their return counts as their dependent, like a minor
                # without pay. Without listed tax units everybody shares one
                # return, so adults keep their blank.
                couple = {
                    name
                    for name in married
                    if not _is_parent_of_filer(people[name], year, default_period)
                }
                claimed = set()
                if _couple_files(
                    members,
                    inputs,
                    adults,
                    couple,
                    _entered_statuses(situation, unit, year, default_period),
                ):
                    claimed = {
                        name
                        for name in members
                        if name not in married
                        and (adults[name] is False or (adults[name] and unit))
                        and _couple_claims(
                            people[name],
                            bool(adults[name]) and name in earners,
                            year,
                            default_period,
                        )
                    }
                for name, variable in _missing_roles(
                    members,
                    inputs,
                    {**adults, **dict.fromkeys(claimed, False)},
                    years,
                    year,
                    earners - claimed,
                    married,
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


def _has_pay(person, year, default_period, *, minor=False):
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


def _entered_statuses(situation, unit, year, default_period):
    """The filing statuses entered for the tax unit in the year."""
    if unit is None or unit[0] != "supplied":
        return set()
    entries = situation["tax_units"][unit[1]]
    return {
        _enum_name(value)
        for start, value in _dated_values(entries, "filing_status", default_period)
        if start is None or start.year == year
    }


def _files_jointly(situation, unit, year, default_period):
    """Whether a joint return is entered for the tax unit in the year."""
    return "JOINT" in _entered_statuses(situation, unit, year, default_period)


def _couple_files(members, inputs, adults, married, statuses):
    """Whether entries name two spouses as the filers, so nobody else can be one.

    An entered status other than JOINT says that they don't file together
    (26 USC 6013(a)), and then the entries don't tell who files.
    """
    if statuses - {"JOINT"}:
        return False
    flagged = {
        flag: {name for name in members if _is_true(inputs[name].get(flag))}
        for flag in (_HEAD, _SPOUSE, _DEPENDENT)
    }
    heads, spouses, dependents = flagged.values()
    by_flags = (
        len(heads) == len(spouses) == 1
        and heads != spouses
        and not (heads | spouses) & dependents
    )
    by_marital_unit = (
        len(married) == 2
        and all(adults[name] for name in married)
        and not married & dependents
    )
    return by_flags or by_marital_unit


def _is_parent_of_filer(person, year, default_period):
    """Whether an entry names this person as the filer's parent or grandparent."""
    return any(
        _is_true(_value_in_year(person, variable, year, default_period, False, True))
        for variable in (
            "is_parent_of_filer_or_spouse",
            "is_grandparent_of_filer_or_spouse",
        )
    )


def _couple_claims(person, adult_with_pay, year, default_period):
    """Whether a person on a couple's return counts as their dependent.

    An unrelated person, one whom another return claims (26 USC 152(e)) and one
    with an entered filer support share of at most half keep their blank. So
    does an adult with pay past the ages of 26 USC 152(c)(3), because the
    income limit of 26 USC 152(d)(1)(B) then decides.
    """

    def value(variable, default):
        return _value_in_year(person, variable, year, default_period, default, True)

    if (
        not _is_true(value("is_related_to_head_or_spouse", True))
        or _is_true(value("claimed_as_dependent_on_another_return", False))
        or _supports_at_most_half(person, year, default_period)
    ):
        return False
    student = _is_true(value("is_full_time_student", False)) or _is_true(
        value("is_full_time_college_student", False)
    )
    age = _to_age_number(value("age", 40))
    return not adult_with_pay or (age is not None and age < (24 if student else 19))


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
    return _supports_at_most_half(person, year, default_period)


def _supports_at_most_half(person, year, default_period):
    """Whether the entered filer share is at most half without an agreement."""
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
        and not _is_true(
            _value_in_year(
                person,
                "is_claimed_under_multiple_support_agreement",
                year,
                default_period,
                False,
                True,
            )
        )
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
