"""Preserve formula defaults in a batch with partially reported overrides."""

from policyengine_us.model_api import where
from policyengine_us.tools.general import has_input_for_period


def prepare_sparse_overrides(situation, variables):
    """Separate explicit amounts from missing rows before Core builds arrays.

    Core fills an omitted row with zero when any other row supplies an input.
    Variables opt in by providing both hidden fields consumed below. A complete
    array passed to the simulation directly continues to override the formula.
    """
    for plural in ("people", "households", "spm_units", "tax_units"):
        rows = situation.get(plural)
        if not isinstance(rows, dict) or len(rows) < 2:
            continue
        for row in rows.values():
            if not isinstance(row, dict):
                continue
            for name in tuple(row):
                marker = f"{name}_was_reported"
                amount = f"{name}_reported_value"
                if marker not in variables or amount not in variables:
                    continue
                values = row.pop(name)
                if values is None:
                    continue
                row[amount] = values
                if isinstance(values, dict):
                    row[marker] = {
                        key: True for key, value in values.items() if value is not None
                    }
                else:
                    row[marker] = True


def with_reported_value(entity, period, name, calculated):
    """Honor explicit zeroes while retaining each other row's calculation."""
    marker = f"{name}_was_reported"
    if not has_input_for_period(entity.simulation, marker, period):
        return calculated
    return where(
        entity(marker, period), entity(f"{name}_reported_value", period), calculated
    )
