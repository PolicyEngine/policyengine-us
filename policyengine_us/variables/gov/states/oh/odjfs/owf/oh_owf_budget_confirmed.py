from policyengine_us.model_api import *


def _set_confirmed_months(holder, period, array):
    """Copy an entry to each month of its period.

    With the variable's own function, core doesn't carry one family's month
    forward when another family enters a year.
    """
    # Dispatch separately so an existing month cannot seed later months.
    for month in period.get_subperiods(MONTH):
        set_input_dispatch_by_period(holder, month, array)


class oh_owf_budget_confirmed(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Ohio OWF budget matches the county budget"
    definition_period = MONTH
    set_input = _set_confirmed_months
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-administrative-code/rule-5101:1-23-20"
    documentation = (
        "Enter true for a month only if the payment standard and countable "
        "income match the county budget. The family must be the assistance "
        "group, gross income must reflect the county's monthly conversion "
        "dropping paycheck cents under OAC 5101:1-23-20(E), and privately "
        "paid care must be entered."
    )

    def formula(spm_unit, period, parameters):
        # A single month's confirmation must not carry forward.
        return False


def confirmed_budget(spm_unit, period):
    """Restore a yearly answer where another family alone entered this month."""
    name = "oh_owf_budget_confirmed"
    confirmed = spm_unit(name, period)
    sim = spm_unit.simulation
    situation = getattr(sim, "situation_input", None) or getattr(
        sim, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("spm_units", {})
    if len(rows) != spm_unit.count or not has_input_for_period(sim, name, period):
        return confirmed
    entries = [row.get(name, {}) for row in rows.values()]
    if not all(isinstance(entry, dict) for entry in entries):
        return confirmed
    month = str(period)
    if not any(month in entry for entry in entries):
        return confirmed
    monthly = [entry.get(month, False) for entry in entries]
    if not np.array_equal(confirmed, monthly):
        return confirmed
    year = period.start.year
    return np.array(
        [
            entry.get(month, entry.get(year, entry.get(str(year), False)))
            for entry in entries
        ],
        dtype=bool,
    )
