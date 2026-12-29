from policyengine_core.periods import period as to_period


def prepare_irmaa_statuses(situation, default_period):
    """Preserve omissions before Core fills the other tax units with SINGLE."""
    units = situation.get("tax_units")
    if not isinstance(units, dict) or len(units) < 2:
        return
    supplied = {}
    for key, unit in units.items():
        if not isinstance(unit, dict):
            return
        values = unit.get("filing_status")
        if not isinstance(values, dict):
            values = {default_period: values}
        supplied[key] = {
            str(to_period(str(year)))
            for year, value in values.items()
            if year is not None and value is not None
        }
        if "medicare_irmaa_filing_status" in unit:
            unit["medicare_irmaa_reported_filing_status"] = unit.pop(
                "medicare_irmaa_filing_status"
            )

    years = set().union(*supplied.values())
    for key, reported in supplied.items():
        missing = years - reported
        if missing:
            units[key]["medicare_irmaa_missing_return_status"] = {
                year: True for year in missing
            }
