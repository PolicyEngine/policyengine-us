import weakref

from policyengine_core import periods
from policyengine_core.errors.read_only_simulation_error import (
    refuse_on_read_only,
)
from policyengine_core.holders.helpers import (
    get_input_branch,
    get_stored_input,
)

from policyengine_us.model_api import *

# Side-map recording exact float64 monthly shares from annual/multi-month
# set_input calls without changing tanf_gross_earned_income's float32 dtype
# (so other states' float32 threshold comparisons remain bit-identical).
_EXACT_F64_INPUTS = weakref.WeakKeyDictionary()


def _recover_input_cents_f64(arr):
    raw = np.asarray(arr, dtype=np.float64)
    if np.asarray(arr).dtype != np.float32:
        return raw
    rounded = np.round(raw, 2)
    return np.where(rounded.astype(np.float32) == np.asarray(arr), rounded, raw)


def _set_tanf_gross_earned_input(holder, period, array):
    refuse_on_read_only(getattr(holder, "simulation", None), "set_input")
    raw_arr = np.asarray(array)
    f64_remaining = _recover_input_cents_f64(raw_arr).copy()
    branch_name = get_input_branch(holder)
    after_instant = period.start.offset(period.size, period.unit)
    sub_period = period.start.period(periods.MONTH)
    sub_periods_to_set = []
    holder_map = _EXACT_F64_INPUTS.get(holder)
    while sub_period.start < after_instant:
        existing_input = get_stored_input(holder, sub_period, branch_name)
        if existing_input is not None:
            exact_existing = None
            if holder_map is not None:
                entry = holder_map.get((branch_name, sub_period))
                if entry is not None and np.array_equal(entry[0], existing_input):
                    exact_existing = entry[1]
            if exact_existing is None:
                exact_existing = _recover_input_cents_f64(existing_input)
            f64_remaining = f64_remaining - exact_existing
        else:
            sub_periods_to_set.append(sub_period)
        sub_period = sub_period.offset(1)

    set_input_divide_by_period(holder, period, array)

    if sub_periods_to_set:
        exact_share = f64_remaining / len(sub_periods_to_set)
        if holder_map is None:
            holder_map = {}
            _EXACT_F64_INPUTS[holder] = holder_map
        for sp in sub_periods_to_set:
            stored_f32 = get_stored_input(holder, sp, branch_name)
            if stored_f32 is not None:
                holder_map[(branch_name, sp)] = (
                    stored_f32.copy(),
                    exact_share.copy(),
                )


def _get_exact_tanf_gross_earned_input_f64(simulation, period, current_values):
    """Return exact float64 share if visible input came from annual/multi-month set_input."""
    holder = simulation.get_holder("tanf_gross_earned_income")
    holder_map = _EXACT_F64_INPUTS.get(holder)
    if not holder_map:
        return None
    stored_keys = set(holder.get_known_branch_periods())
    input_keys = getattr(simulation, "_user_input_keys", set())
    for branch_name in simulation._get_visible_branch_names():
        if (branch_name, period) in stored_keys:
            if ("tanf_gross_earned_income", branch_name, period) not in input_keys:
                return None
            entry = holder_map.get((branch_name, period))
            if entry is not None and np.array_equal(entry[0], current_values):
                return entry[1]
            return None
    return None


class tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Temporary Assistance for Needy Families (TANF) gross earned income"
    unit = USD
    definition_period = MONTH
    set_input = _set_tanf_gross_earned_input

    adds = "gov.hhs.tanf.cash.income.sources.earned"
