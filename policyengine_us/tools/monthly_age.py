"""Keep partial monthly age inputs separate from complete input arrays."""

from policyengine_core import periods


def preserve_partial_monthly_ages(situation, default_period):
    people = situation.get("people")
    if not isinstance(people, dict) or len(people) < 2:
        return
    if any(not isinstance(person, dict) for person in people.values()):
        return
    # Leave monthly age axes to Core, which builds their arrays separately.
    if any(
        axis.get("name") == "monthly_age"
        for group in situation.get("axes") or ()
        for axis in group
    ):
        return

    inputs = {}
    for name, person in people.items():
        values = person.get("monthly_age")
        if values is None:
            continue
        if not isinstance(values, dict):
            values = {default_period: values}
        for key, age in values.items():
            if age is None:
                continue
            try:
                month = periods.period(key)
            except (TypeError, ValueError):
                return  # Core reports invalid input periods.
            # Core distributes longer-period inputs across multiple months.
            if month.unit != periods.MONTH or month.size != 1:
                return
            inputs.setdefault(str(month), {})[name] = age

    if all(len(ages) == len(people) for ages in inputs.values()):
        return

    for person in people.values():
        person.pop("monthly_age", None)
    for month, ages in inputs.items():
        for name, age in ages.items():
            person = people[name]
            if len(ages) == len(people):
                person.setdefault("monthly_age", {})[month] = age
            else:
                person.setdefault("reported_monthly_age", {})[month] = age
                person.setdefault("has_reported_monthly_age", {})[month] = True
