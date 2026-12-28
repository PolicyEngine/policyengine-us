"""Validate unemployment compensation start months before Core stores them."""

from functools import wraps

import numpy as np

from policyengine_core.holders import Holder
from policyengine_core.tools import eval_expression


START_MONTH = "unemployment_compensation_start_month"
VALID_MONTHS = np.arange(13)
INVALID_MONTH = f"{START_MONTH} must be a whole calendar month from 1 to 12, or 0 when not supplied."


def _object_month(value):
    # Core accepts integer strings in input columns. Compare other values
    # with the integer before returning it, including Decimal and Fraction.
    month = int(value)
    if month not in VALID_MONTHS or (
        not isinstance(value, (str, bytes)) and month != value
    ):
        raise ValueError(INVALID_MONTH)
    return month


def validate_start_month(value):
    """Check the values prior to the holder's conversion to int32."""
    try:
        if isinstance(value, str):
            value = eval_expression(value)
        values = np.asarray(value)
        if values.dtype.kind in "biuf" and np.isin(values, VALID_MONTHS).all():
            return values
        if values.dtype.kind in "OSU":
            return np.array(
                [_object_month(month) for month in values.flat], dtype=np.int32
            ).reshape(values.shape)
    except (TypeError, ValueError, OverflowError, SyntaxError) as error:
        raise ValueError(INVALID_MONTH) from error
    raise ValueError(INVALID_MONTH)


def install_start_month_validation():
    # Core calls the holder directly for some situation and input replay paths.
    set_input = Holder.set_input
    if getattr(set_input, "_validates_unemployment_start_month", False):
        return

    @wraps(set_input)
    def set_validated_input(holder, period, array, branch_name="default"):
        if holder.variable.name == START_MONTH and not holder.variable.is_neutralized:
            array = validate_start_month(array)
        return set_input(holder, period, array, branch_name)

    set_validated_input._validates_unemployment_start_month = True
    Holder.set_input = set_validated_input
