from collections import defaultdict

from policyengine_core.data_storage.store_history import next_sequence_number
from policyengine_core.periods import DAY, MONTH, YEAR, period as as_period
from policyengine_core.simulations.helpers import transform_to_strict_syntax

from policyengine_us.tools.general import has_input_for_period


OR_TAX_BEFORE_CREDITS = "or_income_tax_before_credits"
REPORTED_OR_TAX_BEFORE_CREDITS = "or_reported_income_tax_before_credits"
OR_PRIOR_YEAR_TAX = "or_tax_before_credits_in_prior_year"
REPORTED_OR_PRIOR_YEAR_TAX = "or_reported_tax_before_credits_in_prior_year"
OR_REPORTED_INPUT_COMPANIONS = {
    OR_TAX_BEFORE_CREDITS: REPORTED_OR_TAX_BEFORE_CREDITS,
    OR_PRIOR_YEAR_TAX: REPORTED_OR_PRIOR_YEAR_TAX,
}


def oregon_kicker_target_years(key):
    """Calendar-year Period list a Core YEAR-variable selector writes into, or None."""
    if isinstance(key, bool):
        return None
    try:
        period = as_period(key)
    except (ValueError, TypeError):
        return None
    if period.size < 1 or period.start.day != 1 or period.start.month != 1:
        return None
    start = period.start
    end = start.offset(period.size, period.unit)
    is_date = period.unit == DAY and period.size == 1
    is_short_months = period.unit == MONTH and end < start.offset(1, YEAR)
    is_whole_years = (
        period.unit in (YEAR, MONTH) and end.day == 1 and end.month == 1 and end > start
    )
    if is_date or is_short_months:
        return [start.period(YEAR)]
    if is_whole_years:
        years = []
        cur = start.period(YEAR)
        while cur.start < end:
            years.append(cur)
            cur = cur.offset(1)
        return years
    return None


def annual_oregon_kicker_period(key):
    """Calendar year a single-year Core YEAR-variable selector stores into, or None."""
    years = oregon_kicker_target_years(key)
    if years is not None and len(years) == 1:
        return years[0]
    return None


_annual_period = annual_oregon_kicker_period


def _as_numeric_amount(amount):
    if isinstance(amount, bool):
        return None
    if isinstance(amount, (int, float)):
        return float(amount)
    if isinstance(amount, str):
        try:
            return float(amount)
        except ValueError:
            return None
    return None


def _complete_tax_units(situation, tax_units):
    # Match Core's SimulationBuilder.place_people_in_no_group: if the only
    # declared tax unit lists nobody, Core assigns everyone to it; otherwise
    # each unlisted person gets a singleton in declared person order.
    people = situation.get("people")
    if not isinstance(people, dict):
        return
    people_ids = list(map(str, people))
    assigned = set()
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict):
            return
        members = transform_to_strict_syntax(tax_unit.get("members", []))
        if not isinstance(members, list) or any(
            not isinstance(member, str) for member in members
        ):
            return
        assigned.update(members)

    unassigned = [person for person in people_ids if person not in assigned]
    if len(tax_units) == 1 and len(unassigned) == len(people_ids):
        return

    unit_ids = set(map(str, tax_units))
    for person in unassigned:
        unit_id = person
        while unit_id in unit_ids:
            unit_id = f"{unit_id}_"
        tax_units[unit_id] = {"members": [person]}
        unit_ids.add(unit_id)


def _move_sparse_variable(
    situation, tax_units, default_period, public_var, reported_var
):
    tax_axes = [
        axis
        for group in situation.get("axes") or ()
        for axis in group
        if axis.get("name") == public_var
    ]
    if not tax_axes and not any(
        isinstance(tax_unit, dict) and public_var in tax_unit
        for tax_unit in tax_units.values()
    ):
        return

    axis_periods = set()
    for axis in tax_axes:
        raw_period = axis.get("period")
        period = _annual_period(default_period if raw_period is None else raw_period)
        if period is not None:
            axis["name"] = reported_var
            axis["period"] = str(period)
            axis_periods.add(period)

    # Resolve each tax unit's valid single-year and multi-year entries in
    # ascending span length, matching Core's set_input_divide_by_period order.
    reports_by_period = defaultdict(list)
    unit_entries = {}
    for tax_unit in tax_units.values():
        if not isinstance(tax_unit, dict) or public_var not in tax_unit:
            continue
        raw_reports = tax_unit[public_var]
        if isinstance(raw_reports, dict):
            reports = raw_reports.copy()
        elif default_period is not None:
            reports = {default_period: raw_reports}
        else:
            continue
        parsed = []
        for key, amount in reports.items():
            if amount is None:
                continue
            years = oregon_kicker_target_years(key)
            if years is not None:
                parsed.append((len(years), key, years, amount))
        parsed.sort(key=lambda item: item[0])

        resolved = {}
        consumed_keys = set()
        for span_len, key, years, amount in parsed:
            if span_len == 1:
                yr = years[0]
                if yr not in resolved:
                    resolved[yr] = (amount, key, False)
                    consumed_keys.add(key)
            else:
                num_amount = _as_numeric_amount(amount)
                if num_amount is None:
                    continue
                known_sum = 0.0
                missing_years = []
                can_split = True
                for yr in years:
                    if yr in resolved:
                        known_val = _as_numeric_amount(resolved[yr][0])
                        if known_val is None:
                            can_split = False
                            break
                        known_sum += known_val
                    else:
                        missing_years.append(yr)
                if not can_split or not missing_years:
                    # Leave redundant or conflicting multi-year totals in
                    # public_var so Core's own validation handles them.
                    continue
                share = (num_amount - known_sum) / len(missing_years)
                for yr in missing_years:
                    resolved[yr] = (share, key, True)
                consumed_keys.add(key)

        if resolved:
            unit_entries[id(tax_unit)] = (tax_unit, reports, consumed_keys)
            for yr, (amount, key, from_multi) in resolved.items():
                reports_by_period[yr].append((tax_unit, key, amount, from_multi))

    # Core fills omitted entries with zero and treats distinct valid selectors
    # for the same calendar year as separate input_buffer keys. Move sparse
    # years to the hidden companion and canonicalize mixed/multi-year dense
    # selectors to the canonical calendar year string.
    modified_units = set()
    for period, reports in reports_by_period.items():
        reporting_units = {id(tax_unit) for tax_unit, _, _, _ in reports}
        period_str = str(period)
        is_sparse = len(reporting_units) < len(tax_units) or period in axis_periods
        needs_canonicalize = any(
            from_multi or str(key) != period_str for _, key, _, from_multi in reports
        )
        if not is_sparse and not needs_canonicalize:
            continue
        for tax_unit, key, amount, _ in reports:
            uid = id(tax_unit)
            _, tax_inputs, _ = unit_entries[uid]
            tax_inputs.pop(key, None)
            if is_sparse:
                tax_unit.setdefault(reported_var, {})[period_str] = amount
            else:
                tax_inputs[period_str] = amount
            modified_units.add(uid)

    for uid in modified_units:
        tax_unit, tax_inputs, _ = unit_entries[uid]
        if tax_inputs:
            tax_unit[public_var] = tax_inputs
        else:
            del tax_unit[public_var]


def move_sparse_oregon_tax_inputs(situation, default_period):
    """Keep the supplied entries of sparse annual Oregon kicker tax inputs."""
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict):
        return

    public_vars = set(OR_REPORTED_INPUT_COMPANIONS)
    has_axis = any(
        axis.get("name") in public_vars
        for group in situation.get("axes") or ()
        for axis in group
    )
    has_unit_input = any(
        isinstance(tax_unit, dict) and any(v in tax_unit for v in public_vars)
        for tax_unit in tax_units.values()
    )
    if not has_axis and not has_unit_input:
        return
    _complete_tax_units(situation, tax_units)
    if len(tax_units) < 2:
        return

    for public_var, reported_var in OR_REPORTED_INPUT_COMPANIONS.items():
        _move_sparse_variable(
            situation, tax_units, default_period, public_var, reported_var
        )


def read_or_tax_input(tax_unit, variable, period):
    """Read an exact-year input and track writes that would replace its absence."""
    simulation = tax_unit.simulation
    simulation.get_holder(variable)._record_store(period, next_sequence_number())
    if has_input_for_period(simulation, variable, period):
        return tax_unit(variable, period)
