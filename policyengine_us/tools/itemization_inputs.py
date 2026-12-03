"""Preserve which tax units supplied each itemization input."""

import numpy as np
from policyengine_core.periods import YEAR, period as to_period
from policyengine_core.variables import Variable

from policyengine_us.entities import TaxUnit
from policyengine_us.tools.period_branch import has_input

NATIVE_STATE_ELECTION_INPUTS = {
    "AR": "ar_tax_unit_itemizes",
    "CA": "ca_itemizes",
    "DE": "de_tax_unit_itemizes",
    "HI": "hi_itemizes",
    "ID": "id_itemizes",
    "KY": "ky_tax_unit_itemizes",
    "MN": "mn_itemizing",
    "MS": "ms_tax_unit_itemizes",
    "NY": "ny_itemizes",
}
SCHEDULE_A_LINE_5A = "state_and_local_sales_or_income_tax"
MISSING_SALT_AMOUNT = float(np.finfo(np.float32).min)
ITEMIZATION_INPUTS = (
    "tax_unit_itemizes",
    "state_deduction_method",
    "ny_elects_tuition_credit_when_itemizing",
    "state_and_local_sales_tax_elected",
    SCHEDULE_A_LINE_5A,
    *NATIVE_STATE_ELECTION_INPUTS.values(),
)


def _missing(name):
    return MISSING_SALT_AMOUNT if name == SCHEDULE_A_LINE_5A else -1


def add_filed_itemization_inputs(system):
    for name in ITEMIZATION_INPUTS:
        system.add_variable(
            type(
                f"filed_{name}",
                (Variable,),
                {
                    "entity": TaxUnit,
                    "definition_period": YEAR,
                    "value_type": float if name == SCHEDULE_A_LINE_5A else int,
                    "default_value": _missing(name),
                    "label": f"Partially supplied {system.variables[name].label}",
                },
            )
        )


def preserve_partial_itemization_inputs(situation, default_period, system):
    """Move sparse situation inputs out of Core's array-wide overrides."""
    tax_units = situation.get("tax_units")
    people = situation.get("people")
    if not isinstance(people, dict) or not isinstance(tax_units, dict) or not tax_units:
        return situation
    if any(not isinstance(unit, dict) for unit in tax_units.values()):
        return situation

    # Core gives unlisted people their own tax units.
    members = set()
    for unit in tax_units.values():
        listed = unit.get("members", [])
        members.update(map(str, listed if isinstance(listed, list) else [listed]))
    total = len(tax_units) + len(set(map(str, people)) - members)

    for name in ITEMIZATION_INPUTS:
        by_unit = {}
        counts = {}
        try:
            for key, unit in tax_units.items():
                if name not in unit:
                    continue
                raw = unit[name]
                if not isinstance(raw, dict):
                    raw = {default_period: raw}
                values = {}
                for year, value in raw.items():
                    period = to_period(year)
                    if period.unit != YEAR or period.size != 1:
                        raise ValueError("Expected one tax year.")
                    values[str(period)] = value
                for year, value in values.items():
                    if value is not None:
                        counts[year] = counts.get(year, 0) + 1
                by_unit[key] = values
            partial = {year for year, count in counts.items() if count < total}
            encoded = {
                key: {
                    year: system.variables[name].check_set_value(value).item()
                    for year, value in values.items()
                    if year in partial and value is not None
                }
                for key, values in by_unit.items()
            }
        except (TypeError, ValueError):
            # Core validates the original fields and reports the input path.
            continue

        for key, values in encoded.items():
            if not values:
                continue
            unit = tax_units[key]
            remaining = {
                year: value
                for year, value in by_unit[key].items()
                if year not in values
            }
            if remaining:
                unit[name] = remaining
            else:
                del unit[name]
            unit[f"filed_{name}"] = values
    return situation


def filed_input(tax_unit, period, name):
    """Return the supplied values and the tax units they apply to."""
    sim = tax_unit.simulation
    if has_input(sim, name, period):
        return np.asarray(tax_unit(name, period)), np.ones(tax_unit.count, dtype=bool)
    sparse_name = f"filed_{name}"
    if has_input(sim, sparse_name, period):
        value = tax_unit(sparse_name, period)
        return value, value != _missing(name)
    return _missing(name), np.zeros(tax_unit.count, dtype=bool)


def apply_partial_input(tax_unit, period, name, computed):
    """Use the filed value wherever Core is evaluating a sparse input's formula."""
    sparse_name = f"filed_{name}"
    if not has_input(tax_unit.simulation, sparse_name, period):
        return computed
    value = tax_unit(sparse_name, period)
    return np.where(value != _missing(name), value, computed).astype(
        np.asarray(computed).dtype
    )
