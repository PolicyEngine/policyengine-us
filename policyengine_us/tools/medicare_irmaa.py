def mark_missing_return_statuses(situation, default_period):
    """Distinguish an omitted return from an explicit SINGLE in sparse inputs."""
    units = situation.get("tax_units")
    if not isinstance(units, dict) or len(units) < 2:
        return situation
    supplied = {}
    for key, unit in units.items():
        if not isinstance(unit, dict):
            return situation
        values = unit.get("filing_status")
        if not isinstance(values, dict):
            values = {default_period: values}
        supplied[key] = {
            str(year)
            for year, value in values.items()
            if year is not None and value is not None
        }
    # Core supplies the enum default to omitted rows once any return is
    # supplied. Record the gaps before that distinction is lost.
    years = set().union(*supplied.values())
    changed = {}
    for key, reported in supplied.items():
        missing = years - reported
        if missing:
            changed[key] = dict(
                units[key],
                medicare_irmaa_missing_return_status={year: True for year in missing},
            )
    if not changed:
        return situation
    return dict(situation, tax_units={**units, **changed})
