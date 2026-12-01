def preserve_ut_ccap_person_reports(situation):
    """Keep person-level input presence when Core fills omitted slots with zeros."""
    people = situation.get("people")
    if not isinstance(people, dict):
        return

    for person in people.values():
        if not isinstance(person, dict):
            continue
        for source, reported in (
            ("childcare_hours_per_week", "ut_ccap_annual_hours_reported"),
            ("pre_subsidy_childcare_expenses", "ut_ccap_provider_charge_reported"),
        ):
            values = person.get(source)
            if isinstance(values, dict):
                periods = {
                    period: True
                    for period, value in values.items()
                    if value is not None
                }
                if periods:
                    person.setdefault(reported, periods)
            elif values is not None:
                person.setdefault(reported, True)
