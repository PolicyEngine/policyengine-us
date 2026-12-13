"""Give people without a monthly age their yearly one."""

from policyengine_core import periods

AGE = "age"
MONTHLY_AGE = "monthly_age"


def _period(value):
    """The period a situation's key names, or None if it isn't one."""
    try:
        return periods.period(str(value))
    except ValueError:
        return None


def _inputs(person, variable, default_period):
    """``person``'s values for ``variable`` as {period: value}, without nulls."""
    values = person.get(variable)
    if not isinstance(values, dict):
        values = {default_period: values}
    parsed = {_period(key): value for key, value in values.items()}
    return {
        key: value
        for key, value in parsed.items()
        if key is not None and value is not None
    }


def _latest(inputs, period):
    """The key Core reads a yearly value from: the last to start by ``period``."""
    started = [key for key in inputs if key.start.year <= period.start.year]
    return max(started, key=lambda key: key.start, default=None)


def fill_missing_monthly_ages(situation, default_period, default_age):
    """Enter ``age`` as ``monthly_age`` for each person who has none.

    Once a situation gives one person a ``monthly_age`` for a month, Core fills
    in 0 for everyone else that month, so an adult reads as a newborn. Without
    an entry the formula would give their yearly ``age``, so enter that. A
    person whose ``age`` an axis changes gets a matching ``monthly_age`` axis.
    """
    if not isinstance(situation, dict) or not isinstance(situation.get("people"), dict):
        return situation
    people = situation["people"]
    axes = situation.get("axes") or []
    if not all(isinstance(person, dict) for person in people.values()) or not all(
        isinstance(group, (list, tuple))
        and all(isinstance(axis, dict) for axis in group)
        for group in axes
    ):
        # Core reports what is wrong.
        return situation

    def axis_period(axis):
        return _period(axis.get("period") or default_period)

    entered = {
        name: _inputs(person, MONTHLY_AGE, default_period)
        for name, person in people.items()
    }
    months = {period for inputs in entered.values() for period in inputs}
    months |= {
        axis_period(axis)
        for group in axes
        for axis in group
        if axis.get("name") == MONTHLY_AGE
    }
    months = sorted(
        (
            period
            for period in months
            if period is not None and period.unit in (periods.MONTH, periods.YEAR)
        ),
        key=str,
    )
    if not months:
        return situation

    filled = {}
    added_axes = [[] for _ in axes]
    for index, (name, person) in enumerate(people.items()):
        ages = _inputs(person, AGE, default_period)
        age_axes = [
            (number, axis, axis_period(axis))
            for number, group in enumerate(axes)
            for axis in group
            if axis.get("name") == AGE and (axis.get("index") or 0) == index
        ]
        new = {}
        for month in months:
            if any(own.contains(month) for own in entered[name]):
                continue
            # Core divides an amount entered for a longer period by its months.
            size = month.size_in_months
            swept = [key for _, _, key in age_axes if key is not None]
            source = _latest([*ages, *swept], month)
            age = ages.get(source, default_age)
            try:
                new[str(month)] = float(age) * size
            except (TypeError, ValueError):
                # Core reports an age that isn't a number.
                continue
            for number, axis, key in age_axes:
                if key is not None and key == source:
                    added_axes[number].append(
                        {
                            **axis,
                            "name": MONTHLY_AGE,
                            "period": str(month),
                            "min": axis["min"] * size,
                            "max": axis["max"] * size,
                        }
                    )
        if new:
            own_values = {str(key): value for key, value in entered[name].items()}
            filled[name] = {**person, MONTHLY_AGE: {**own_values, **new}}
    if not filled:
        return situation
    result = {**situation, "people": {**people, **filled}}
    if any(added_axes):
        result["axes"] = [
            [*group, *added] for group, added in zip(axes, added_axes, strict=True)
        ]
    return result
