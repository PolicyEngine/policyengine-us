import hashlib
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache, wraps
from inspect import signature
from pathlib import Path
from policyengine_core.reforms import Reform as CoreReform
from policyengine_core.taxbenefitsystems import TaxBenefitSystem
from policyengine_us.entities import *
from policyengine_us.parameters.gov.irs.uprating import (
    set_irs_uprating_parameter,
)
from policyengine_core.simulations import (
    Simulation as CoreSimulation,
    Microsimulation as CoreMicrosimulation,
    IndividualSim as CoreIndividualSim,
)
from policyengine_core.errors.read_only_simulation_error import refuse_on_read_only
from policyengine_us.variables.household.demographic.geographic.state.in_state import (
    create_50_state_variables,
)
from policyengine_us.variables.household.demographic.geographic.state_code import (
    StateCode,
)
from policyengine_us.variables.household.demographic.geographic.state_name import (
    StateName,
)
from policyengine_us.tools.parameters import (
    EARLIEST_STRUCTURAL_REFORM_YEAR,
    FIRST_MODELED_YEAR,
    backdate_parameters,
)
from policyengine_us.reforms import create_structural_reforms_from_parameters
from policyengine_us.parameters.uprating_extensions import (
    CURRENT_LAW_PAYROLL_CAP_COPIES,
)
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)
from policyengine_core.parameters.operations.homogenize_parameters import (
    homogenize_parameter_structures,
)
from policyengine_core.parameters.operations.interpolate_parameters import (
    interpolate_parameters,
)
from policyengine_core.parameters.operations.propagate_parameter_metadata import (
    propagate_parameter_metadata,
)
from policyengine_core.parameters.operations.uprate_parameters import (
    uprate_parameters,
)
from .tools.default_uprating import add_default_uprating
from .tools.general import record_model_variable_classes
from .tools.marital_units import infer_missing_marital_units
from .tools.only_household import put_everyone_in_only_household
from .tools.tob import TobCalculationMixin
from .tools.social_security_inputs import (
    SOCIAL_SECURITY_COMPONENTS,
    holds_dataset_inputs,
    install_social_security_input_compatibility,
    migrate_social_security_inputs,
)
from .tools.section_911 import validate_section_911_batch_inputs
from .tools.ltss_home_share_inputs import install_ltss_home_share_sync
from .tools.ltss_inputs import (
    LTSS_DERIVED_PRECISION_KEYS as _LTSS_DERIVED_PRECISION_KEYS,
    LTSS_EXPLICIT_MARKER_PAIRS as _LTSS_EXPLICIT_MARKER_PAIRS,
    LTSS_PRECISION_MAP as _LTSS_PRECISION_MAP,
    LTSS_PRECISION_PAIRS as _LTSS_PRECISION_PAIRS,
    install_ltss_input_sync,
)
from .tools.part_d_lis_payment_inputs import (
    install_part_d_lis_payment_allocation_tracking,
)
from .tools.unemployment_compensation_inputs import install_start_month_validation
from .tools.ltss_mn_inputs import (
    install_ltss_mn_input_hooks,
    preprocess_ltss_mn_situation,
)
from .tools.per_capita_uprating import (
    NATIONAL_TOTAL_MARKER,
    DerivedSeriesWriteError,
    ScoringOnlyUpratingError,
    add_per_capita_parameters_for_parameter_uprating,
    add_per_capita_uprating,
    carries_marker_itself,
    check_no_scoring_only_uprating,
    derived_per_capita_series,
    derived_series_path,
    detached_copy,
    is_national_total_path,
    newly_marked_per_capita_series,
    per_capita_nodes_unchanged,
    per_capita_series_state,
    refresh_existing_per_capita_series,
    refuse_direct_writes,
    refuse_series_keys,
    remove_per_capita_series,
    restore_child_order,
    restore_per_capita_series,
    series_read_but_missing,
    stale_per_capita_series,
    total_uprated_inputs,
    written_per_capita_series,
)
from policyengine_us.data.dataset_schema import (
    _DEFAULT_TIME_PERIOD,
    US_ENTITIES,
    USSingleYearDataset,
    USMultiYearDataset,
)

from typing import Annotated
from spm_calculator.policyengine_adapter import build_policyengine_variables
from policyengine_us.spm import (
    SHARED_TREE_MARK,
    ForeignParameterTreeError,
    SharedParameterPolicy,
    SPMSimulationMixin,
    bind_private_entities,
    clone_spm_system,
    create_spm_provider,
    mark_tree_shared,
    holds_own_tree,
    own_installed_tree,
    parameters_without_detaching as _tree_without_detaching,
    refuse_tree_after_failure,
    refuse_unowned_tree,
    plain_policy_copy,
    tree_is_shared,
    watch_modifier,
)

install_social_security_input_compatibility()
install_start_month_validation()
install_ltss_home_share_sync()
install_ltss_input_sync()
install_ltss_mn_input_hooks()
install_part_d_lis_payment_allocation_tracking()

COUNTRY_DIR = Path(__file__).parent

CURRENT_YEAR = 2026
# Structural-reform checks start here rather than at CURRENT_YEAR, so moving the
# default calculation year does not stop reforms from earlier years applying.
DEFAULT_START_DATE = f"{EARLIEST_STRUCTURAL_REFORM_YEAR}-01-01"

# Certified Microcosm build (primary-source US microdata), pinned by build id.
# Microcosm ships from a Hugging Face *dataset* repo, hence the `hf://datasets/`
# prefix handled in `_resolve_dataset_path`.
DEFAULT_DATASET = "hf://datasets/policyengine/populace-us/populace_us_2024.h5@populace-us-2024-spm-20260909"
# Content hash of the certified build the default URI must resolve to.
#
# A Hugging Face tag is a mutable pointer: re-tagging the repository, or a
# truncated or substituted download, would hand the model another schema-valid
# H5 and change every standalone-country result with no rejection anywhere.
# Only the country's own default is checked - an explicit `dataset=` argument
# names the caller's own artifact and remains the caller's responsibility.
DEFAULT_DATASET_SHA256 = (
    "6496cc4393d4d3c6574f76eca231de5898c803b9067645591fd5c4d3e65aee84"
)


@dataclass(frozen=True, eq=False)
class UnreformedBuild:
    """What a system built without a reform records to derive reform systems.

    It holds no reference to the system, so a copy or clone that carries it
    does not keep the original's parameter tree alive.
    """

    # The registry before the structural reforms and per-state variables.
    variables_before_reforms: dict
    # Copies, taken at the same point, of the variables in that registry that
    # uprate by a national total. ``add_per_capita_uprating`` later points the
    # registry's own objects at the per-capita series in place.
    total_uprated_variables: dict
    # The per-capita series ``add_per_capita_uprating`` added to the tree
    # after that point, and copies, as they stood at that point, of those it
    # replaced when it refreshed them.
    per_capita_series_added: frozenset
    per_capita_series_replaced: dict
    # The order of the children of each node holding a replaced series, at
    # that point: a refresh moves the series to the end of its parent.
    per_capita_parent_child_order: dict
    # The children of those nodes when construction finished.
    per_capita_parent_children: dict
    # The registry when construction finished.
    variables: dict


def _sync_ltss_set_input(sim, base_set_input, variable_name, period, value):
    # Precision residuals and determination provenance are synchronized via
    # install_ltss_input_sync() across all Core and US Simulation paths.
    return None


_PENDING_LTCI_MULTIDIM = ContextVar("_pe_us_pending_ltci_multidim", default=None)
_CSRA_SENTINEL_PERIOD = ContextVar("_ltss_csra_sentinel_period", default=None)
_IN_CSRA_BUILD = ContextVar("_ltss_in_csra_build", default=False)
_IN_CSRA_CALC = ContextVar("_ltss_in_csra_calc", default=False)
# Core passes the system and period to preprocess_situation, but only the
# builder sees which simulation (if any) is receiving the inputs.
_ENTITY_BUILD_SIMULATION = ContextVar("_entity_build_simulation", default=None)


def _core_latest_input_key(p_obj, def_period="month"):
    from policyengine_core import periods as pe_periods

    try:
        from policyengine_core.simulations import simulation as _pe_sim_mod

        if hasattr(_pe_sim_mod, "_latest_input_key"):
            return _pe_sim_mod._latest_input_key(p_obj, def_period)
    except Exception:
        pass
    return (
        p_obj.unit == def_period,
        p_obj.start,
        p_obj.stop,
        pe_periods.unit_weight(p_obj.unit),
        str(p_obj),
    )


def _resolve_param_node(parameters, param_path):
    node = parameters
    for part in str(param_path).split("."):
        node = getattr(node, part)
    return node


def _core_uprating_factor(
    parameters, uprating_path, src_start, dst_start, user="A variable"
):
    if not uprating_path or parameters is None:
        return 1.0
    # Outside the try below, which turns any failure into no uprating. Core
    # sets ``uprating`` as a string; anything else fails in the try, as before.
    if isinstance(uprating_path, str):
        check_no_scoring_only_uprating(parameters, {user: uprating_path})
    try:
        from policyengine_core.simulations import simulation as _pe_sim_mod

        uprating_param = _resolve_param_node(parameters, uprating_path)

        def _idx_val(inst):
            if hasattr(_pe_sim_mod, "_uprating_index_value"):
                return _pe_sim_mod._uprating_index_value(uprating_param, inst)
            val = uprating_param(inst)
            if val is not None:
                return val
            defined = [
                v_at
                for v_at in getattr(uprating_param, "values_list", [])
                if v_at.value is not None
            ]
            if not defined:
                return None
            inst_s = str(inst)
            for v_at in defined:
                if v_at.instant_str <= inst_s:
                    return v_at.value
            return defined[-1].value

        v_src = _idx_val(src_start)
        v_dst = _idx_val(dst_start)
        if v_src is None or v_dst is None or v_src == 0:
            return 1.0
        return float(v_dst) / float(v_src)
    except Exception:
        return 1.0


def _is_valid_ltci_axis(ax, n_people):
    import math
    import numpy as np

    ax_i = ax.get("index", 0)
    if (
        not isinstance(ax_i, (int, np.integer))
        or isinstance(ax_i, bool)
        or not (0 <= int(ax_i) < n_people)
    ):
        return False
    cnt = ax.get("count")
    if not isinstance(cnt, (int, np.integer)) or isinstance(cnt, bool) or int(cnt) < 1:
        return False
    try:
        mn = float(ax["min"])
        mx = float(ax["max"])
        if not (math.isfinite(mn) and math.isfinite(mx)):
            return False
    except Exception:
        return False
    return True


_NY_ALIAS_VARS = frozenset(
    {
        "ny_tax_unit_is_required_to_file",
        "spouse_separate_adjusted_gross_income",
        "spouse_separate_tax_unit_size",
        "ny_elects_tuition_credit_when_itemizing",
        "ny_itemizes",
        "separate_filer_itemizes",
        "tax_unit_itemizes",
    }
)


class _NyAliasScratchPop:
    def __init__(self, count, entity):
        self.count = count
        self.entity = entity
        self.simulation = None


_NY_TRACKED_TAX_UNIT_VARS = frozenset(
    {
        "ny_tax_unit_is_required_to_file",
        "ny_itemizes",
        "ny_elects_tuition_credit_when_itemizing",
        "separate_filer_itemizes",
        "tax_unit_itemizes",
        "spouse_separate_adjusted_gross_income",
        "spouse_separate_tax_unit_size",
    }
)


def _compact_ny_provenance_situation(input_dict):
    """Extract only tracked NY/separate-filer tax-unit inputs and axes so
    unrelated simulations and repeated rebuilds do not retain full copies."""
    if not isinstance(input_dict, dict):
        return None
    import copy as _copy_ny_p

    compact = {}
    tus = input_dict.get("tax_units")
    if isinstance(tus, dict):
        kept_tus = {}
        any_var = False
        for uid, tu_data in tus.items():
            if not isinstance(tu_data, dict):
                kept_tus[uid] = {}
                continue
            sub = {
                k: _copy_ny_p.deepcopy(v)
                for k, v in tu_data.items()
                if k in _NY_TRACKED_TAX_UNIT_VARS
            }
            if sub:
                any_var = True
            kept_tus[uid] = sub
        if any_var:
            compact["tax_units"] = kept_tus
    axes = input_dict.get("axes")
    if isinstance(axes, (list, tuple)) and axes:
        has_tracked_ax = any(
            isinstance(ax, dict) and ax.get("name") in _NY_TRACKED_TAX_UNIT_VARS
            for grp in axes
            if isinstance(grp, (list, tuple))
            for ax in grp
        )
        if has_tracked_ax or "tax_units" in compact:
            compact["axes"] = _copy_ny_p.deepcopy(axes)
    if not compact:
        return None
    if "tax_units" not in compact and isinstance(tus, dict):
        compact["tax_units"] = {uid: {} for uid in tus}
    return compact


def _permute_ny_tracked_holders_on_reorder(builder, population):
    """If a rebuild reorders or partially replaces tax-unit IDs, align stored
    input arrays for tracked NY/separate-filer holders with the new ID order,
    initializing newly added IDs to variable defaults and returning
    ``(src_map, rollback_snaps)`` so failed builds can restore originals."""
    import numpy as _np_pr
    from policyengine_core.holders import Holder as _PrHolder
    from policyengine_core.holders.helpers import get_stored_input as _pr_get_stored

    old_raw = getattr(population, "ids", None)
    if old_raw is None or len(old_raw) == 0:
        return None, []
    try:
        new_raw = builder.get_ids("tax_units")
    except Exception:
        return None, []
    if new_raw is None or len(new_raw) != len(old_raw):
        return None, []
    old_ids = [str(x) for x in old_raw]
    new_ids = [str(x) for x in new_raw]
    old_idx = {uid: i for i, uid in enumerate(old_ids)}
    if old_ids == new_ids:
        return None, []
    src_map = [old_idx.get(uid) for uid in new_ids]
    any_overlap = any(old_i is not None for old_i in src_map)
    n_base = len(src_map)
    sim_obj = getattr(population, "simulation", None)
    sim_bn = (
        getattr(sim_obj, "branch_name", "default") if sim_obj is not None else "default"
    )
    vis_bns = (
        sim_obj._get_visible_branch_names()
        if sim_obj is not None and hasattr(sim_obj, "_get_visible_branch_names")
        else (sim_bn,)
    )
    raw_set = getattr(_PrHolder.set_input, "__wrapped__", _PrHolder.set_input)
    raw_del = getattr(_PrHolder.delete_arrays, "__wrapped__", _PrHolder.delete_arrays)
    rollback_snaps = []
    for vname in _NY_TRACKED_TAX_UNIT_VARS:
        try:
            holder = population.get_holder(vname)
        except Exception:
            continue
        if holder is None:
            continue
        for bn in vis_bns:
            try:
                in_ps = list(holder.get_input_periods(bn))
            except Exception:
                continue
            for p_in in in_ps:
                arr = _pr_get_stored(holder, p_in, bn)
                if arr is None:
                    continue
                arr_np = _np_pr.asarray(arr)
                n_arr = len(arr_np)
                if n_arr == n_base or (n_arr > 0 and n_arr % n_base == 0):
                    rollback_snaps.append((holder, bn, p_in, arr_np.copy()))
                    if not any_overlap:
                        raw_del(holder, p_in, branch_name=bn)
                        continue
                    n_cells = n_arr // n_base
                    reordered = holder.variable.default_array(n_arr)
                    if (
                        isinstance(reordered, _np_pr.ndarray)
                        and reordered.dtype != arr_np.dtype
                    ):
                        reordered = _np_pr.full(
                            n_arr, holder.variable.default_value, dtype=arr_np.dtype
                        )
                    for cell in range(n_cells):
                        off = cell * n_base
                        for new_i, old_i in enumerate(src_map):
                            if old_i is not None:
                                reordered[off + new_i] = arr_np[off + old_i]
                    raw_set(holder, p_in, reordered, branch_name=bn)
    return src_map, rollback_snaps


_NY_POP_SNAP_ATTRS = (
    "ids",
    "_ids",
    "count",
    "members_entity_id",
    "_members_entity_id",
    "members_role",
    "_members_role",
    "members_position",
    "_members_position",
    "members_legacy_role",
    "_members_legacy_role",
)


def _snapshot_ny_build_populations(simulation):
    if simulation is None:
        return None
    import copy as _copy_ps

    pop_snaps = []
    for pop in (getattr(simulation, "populations", None) or {}).values():
        attrs = {}
        for attr in _NY_POP_SNAP_ATTRS:
            if attr in pop.__dict__:
                val = pop.__dict__[attr]
                attrs[attr] = (
                    True,
                    val.copy() if hasattr(val, "copy") else _copy_ps.deepcopy(val),
                )
            else:
                attrs[attr] = (False, None)
        pop_snaps.append((pop, attrs))
    has_base_ids = "_ny_base_tu_ids" in simulation.__dict__
    base_ids_val = (
        list(simulation.__dict__["_ny_base_tu_ids"])
        if has_base_ids and isinstance(simulation.__dict__["_ny_base_tu_ids"], list)
        else simulation.__dict__.get("_ny_base_tu_ids")
    )
    return (pop_snaps, has_base_ids, base_ids_val)


def _restore_ny_build_populations(simulation, pop_snap):
    if simulation is None or pop_snap is None:
        return
    pop_snaps, has_base_ids, base_ids_val = pop_snap
    for pop, attrs in pop_snaps:
        for attr, (had, val) in attrs.items():
            if had:
                pop.__dict__[attr] = val.copy() if hasattr(val, "copy") else val
            else:
                pop.__dict__.pop(attr, None)
    if has_base_ids:
        simulation.__dict__["_ny_base_tu_ids"] = (
            list(base_ids_val) if isinstance(base_ids_val, list) else base_ids_val
        )
    else:
        simulation.__dict__.pop("_ny_base_tu_ids", None)


def _restore_ny_reorder_snaps(rollback_snaps):
    if not rollback_snaps:
        return
    from policyengine_core.holders import Holder as _PrHolder

    raw_set = getattr(_PrHolder.set_input, "__wrapped__", _PrHolder.set_input)
    for holder, bn, p_in, saved_arr in reversed(rollback_snaps):
        try:
            raw_set(holder, p_in, saved_arr, branch_name=bn)
        except Exception:
            pass


def _merge_mixed_ny_alias_buffers(builder, population):
    """Resolve mixed period-alias keys across tax-unit rows using Core's own Holder."""
    if population.entity.plural != "tax_units":
        return []
    src_map, rollback_snaps = _permute_ny_tracked_holders_on_reorder(
        builder, population
    )
    if rollback_snaps:
        prev_snaps = getattr(builder, "_ny_reorder_snaps", None)
        if isinstance(prev_snaps, list):
            prev_snaps.extend(rollback_snaps)
    row_masks = getattr(builder, "_ny_row_masks", None)
    row_orders = getattr(builder, "_ny_row_orders", None)
    if not isinstance(row_masks, dict) or not row_masks:
        return rollback_snaps
    import numpy as _np_ny
    from policyengine_core import periods as _ny_periods
    from policyengine_core.errors import PeriodMismatchError
    from policyengine_core.holders import Holder as _NyScratchHolder
    from policyengine_core.holders.helpers import get_stored_input as _ny_get_stored
    from policyengine_core.simulations.simulation_builder import (
        _buffer_period as _ny_buffer_period,
    )

    n_total = builder.get_count("tax_units")
    if n_total <= 1:
        return
    n_base = builder.entity_counts.get("tax_units", n_total)
    cell_count = n_total // n_base if n_base > 0 and n_total % n_base == 0 else 1
    sim_obj = getattr(population, "simulation", None)
    branch_name = (
        getattr(sim_obj, "branch_name", "default") if sim_obj is not None else "default"
    )

    for vname, key_map in list(row_masks.items()):
        buf = builder.input_buffer.get(vname)
        if not isinstance(buf, dict) or not buf:
            continue
        if len(buf) == 1:
            only_p = _ny_buffer_period(next(iter(buf)))
            if only_p.unit == _ny_periods.YEAR and only_p.size == 1:
                continue
        if set(buf) != set(key_map):
            continue
        try:
            variable = population.entity.get_variable(vname)
        except Exception:
            continue
        expanded_masks = {}
        expanded_arrays = {}
        for key, vals in buf.items():
            arr = _np_ny.tile(vals, n_total // len(vals))
            expanded_arrays[key] = arr
            raw_idxs = key_map.get(key, ())
            if cell_count > 1 and max(raw_idxs, default=-1) < n_base:
                expanded_masks[key] = {
                    c * n_base + idx for c in range(cell_count) for idx in raw_idxs
                }
            else:
                expanded_masks[key] = set(raw_idxs)

        v_orders = row_orders.get(vname, {}) if isinstance(row_orders, dict) else {}
        sig_groups = {}
        for row in range(n_total):
            base_row = row % n_base if cell_count > 1 else row
            ordered_keys = v_orders.get(base_row)
            if ordered_keys:
                sig_list = [
                    key
                    for key in ordered_keys
                    if key in expanded_masks and row in expanded_masks[key]
                ]
                for key in buf:
                    if key not in sig_list and row in expanded_masks[key]:
                        sig_list.append(key)
                sig = tuple(sig_list)
            else:
                sig = tuple(key for key in buf if row in expanded_masks[key])
            sig_groups.setdefault(sig, []).append(row)
        has_non_year_key = any(
            _ny_buffer_period(k).unit != _ny_periods.YEAR
            or _ny_buffer_period(k).size != 1
            for k in buf
        )
        if not sig_groups or (len(sig_groups) <= 1 and not has_non_year_key):
            continue

        # Capture any pre-existing stored inputs on the target holder's
        # "default" storage tier (where finalize_variables_init writes),
        # along with their explicit-input masks so omitted placeholders on
        # other rows never block sub-period aliases and caller-branch
        # overrides are never copied into default storage.
        existing_inputs = {}
        existing_exp = {}
        existing_holder = (
            population.get_holder(vname) if hasattr(population, "get_holder") else None
        )
        if existing_holder is not None:
            from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                _tax_unit_explicit_input_mask as _ny_exp_mask,
            )

            try:
                exist_periods = list(existing_holder.get_input_periods("default"))
            except Exception:
                exist_periods = []
            for p_ex in sorted(exist_periods, key=_ny_periods.key_period_size):
                ex_arr = _ny_get_stored(existing_holder, p_ex, "default")
                if ex_arr is not None and len(ex_arr) == n_total:
                    existing_inputs[p_ex] = _np_ny.asarray(ex_arr).copy()
                    exp_m = _ny_exp_mask(
                        population, vname, p_ex, storage_branch="default"
                    )
                    if src_map is not None and exp_m is not None:
                        exp_arr = _np_ny.asarray(exp_m, dtype=bool)
                        n_sm = len(src_map)
                        if len(exp_arr) == n_sm or (
                            len(exp_arr) > 0 and len(exp_arr) % n_sm == 0
                        ):
                            remapped = _np_ny.zeros(len(exp_arr), dtype=bool)
                            for c_m in range(len(exp_arr) // n_sm):
                                off_m = c_m * n_sm
                                for ni_m, oi_m in enumerate(src_map):
                                    if oi_m is not None:
                                        remapped[off_m + ni_m] = exp_arr[off_m + oi_m]
                            exp_m = remapped
                    existing_exp[p_ex] = exp_m

        single_period_alias = len(buf) == 1
        merged_by_period = {}
        for sig, rows in sig_groups.items():
            if not sig:
                continue
            input_periods = [_ny_buffer_period(k) for k in sig]
            overlap_ex = [
                p_ex
                for p_ex in existing_inputs
                if any(
                    p_ex.start <= p_val.stop and p_ex.stop >= p_val.start
                    for p_val in input_periods
                )
            ]
            sub_groups = {}
            for row in rows:
                ex_sig = tuple(
                    p_ex
                    for p_ex in overlap_ex
                    if existing_exp.get(p_ex) is not None
                    and len(existing_exp[p_ex]) == n_total
                    and bool(existing_exp[p_ex][row])
                )
                sub_groups.setdefault(ex_sig, []).append(row)
            for ex_sig, sub_rows in sub_groups.items():
                scratch_holder = _NyScratchHolder(
                    variable, _NyAliasScratchPop(len(sub_rows), population.entity)
                )
                for p_ex in ex_sig:
                    if variable.end is None or p_ex.start.date <= variable.end:
                        scratch_holder.set_input(
                            p_ex, existing_inputs[p_ex][sub_rows].copy()
                        )
                for p_val in sorted(input_periods, key=_ny_periods.key_period_size):
                    sub_arr = expanded_arrays[str(p_val)][sub_rows]
                    if variable.end is None or p_val.start.date <= variable.end:
                        try:
                            scratch_holder.set_input(p_val, sub_arr)
                        except PeriodMismatchError as err:
                            if (
                                err.input_index is not None
                                and 0 <= err.input_index < len(sub_rows)
                            ):
                                err.input_index = sub_rows[err.input_index]
                            raise
                for p_out in scratch_holder.get_known_periods():
                    out_arr = scratch_holder.get_array(p_out)
                    if out_arr is None:
                        continue
                    if p_out not in merged_by_period:
                        if not single_period_alias and p_out in existing_inputs:
                            merged_by_period[p_out] = existing_inputs[p_out].copy()
                        else:
                            merged_by_period[p_out] = variable.default_array(n_total)
                        if (
                            out_arr.dtype != merged_by_period[p_out].dtype
                            and out_arr.dtype == _np_ny.float64
                        ):
                            merged_by_period[p_out] = merged_by_period[p_out].astype(
                                _np_ny.float64
                            )
                    merged_by_period[p_out][sub_rows] = out_arr

        if merged_by_period:
            builder.input_buffer[vname] = {
                str(p_out): arr_out for p_out, arr_out in merged_by_period.items()
            }
            if not single_period_alias:
                merged_map = getattr(builder, "_ny_merged_periods", None)
                if isinstance(merged_map, dict):
                    merged_map.setdefault(vname, set()).update(merged_by_period.keys())


_NY_PROV_SEQ = [0]


def _next_ny_prov_seq() -> int:
    _NY_PROV_SEQ[0] += 1
    return _NY_PROV_SEQ[0]


def _install_ltci_multidim_hook():
    from policyengine_core.simulations.simulation import Simulation as CoreSimBuild
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    orig_build = SimulationBuilder.build_from_entities
    if not getattr(orig_build, "_clears_ltci_multidim", False):

        @wraps(orig_build)
        def wrapped_build_from_entities(
            self, tax_benefit_system, input_dict, simulation=None, *args, **kwargs
        ):
            was_initialized = simulation is not None and bool(
                getattr(simulation, "_ltss_init_done", False)
            )
            pop_snap_ny = (
                _snapshot_ny_build_populations(simulation) if was_initialized else None
            )
            self._ny_row_masks = {}
            self._ny_row_orders = {}
            self._ny_merged_periods = {}
            self._ny_reorder_snaps = []
            self._ny_pending_axes = (
                input_dict.get("axes") if isinstance(input_dict, dict) else None
            )
            tok_b = _IN_CSRA_BUILD.set(True)
            target = _ENTITY_BUILD_SIMULATION.set(simulation)
            merged_periods_snapshot = {}
            try:
                sim = orig_build(
                    self, tax_benefit_system, input_dict, simulation, *args, **kwargs
                )
                merged_periods_snapshot = {
                    k: set(v)
                    for k, v in (
                        getattr(self, "_ny_merged_periods", None) or {}
                    ).items()
                }
            except BaseException:
                _restore_ny_reorder_snaps(getattr(self, "_ny_reorder_snaps", None))
                _restore_ny_build_populations(simulation, pop_snap_ny)
                raise
            finally:
                self._ny_row_masks = None
                self._ny_row_orders = None
                self._ny_merged_periods = None
                self._ny_reorder_snaps = None
                self._ny_pending_axes = None
                _ENTITY_BUILD_SIMULATION.reset(target)
                _IN_CSRA_BUILD.reset(tok_b)
                _PENDING_LTCI_MULTIDIM.set(None)
                _CSRA_SENTINEL_PERIOD.set(None)
            if sim is not None:
                sim._ltss_init_done = True
                try:
                    _eids_ny = getattr(self, "entity_ids", None)
                    if isinstance(_eids_ny, dict) and "tax_units" in _eids_ny:
                        sim._ny_base_tu_ids = [str(_u) for _u in _eids_ny["tax_units"]]
                except Exception:
                    pass
                if isinstance(input_dict, dict):
                    try:
                        import copy

                        copied_in = copy.deepcopy(input_dict)
                        def_p = getattr(self, "default_period", None)
                        seq = _next_ny_prov_seq()
                        sim._ltss_builder_input = copied_in
                        sim._ltss_builder_default_period = def_p
                        sim._ltss_builder_seq = seq
                        compact_ny = _compact_ny_provenance_situation(input_dict)
                        if compact_ny is not None:
                            _cur_b_ids = getattr(sim, "_ny_base_tu_ids", None)
                            if isinstance(_cur_b_ids, list) and _cur_b_ids:
                                compact_ny["_base_tu_ids"] = list(_cur_b_ids)
                        if compact_ny is not None or merged_periods_snapshot:
                            prev_hist = getattr(sim, "_ltss_builder_history", None)
                            hist = (
                                list(prev_hist) if isinstance(prev_hist, list) else []
                            )
                            new_entry = (
                                compact_ny or {},
                                def_p,
                                seq,
                                "default",
                                merged_periods_snapshot,
                            )
                            # Compact consecutive identical tracked-build snapshots
                            # so repeated rebuilds stay O(1) in memory and replay.
                            if (
                                hist
                                and isinstance(hist[-1], tuple)
                                and len(hist[-1]) >= 5
                                and hist[-1][0] == new_entry[0]
                                and hist[-1][1] == new_entry[1]
                                and hist[-1][3] == new_entry[3]
                                and hist[-1][4] == new_entry[4]
                            ):
                                hist[-1] = new_entry
                            else:
                                hist.append(new_entry)
                            sim._ltss_builder_history = hist
                    except Exception:
                        pass
                if was_initialized:
                    try:
                        sim.drop_computed_arrays()
                    except Exception:
                        pass
            return sim

        wrapped_build_from_entities._clears_ltci_multidim = True
        SimulationBuilder.build_from_entities = wrapped_build_from_entities

    orig_build_vars = getattr(SimulationBuilder, "build_from_variables", None)
    if callable(orig_build_vars) and not getattr(
        orig_build_vars, "_tracks_ltss_csra_build", False
    ):

        @wraps(orig_build_vars)
        def wrapped_build_from_variables(
            self, tax_benefit_system, input_dict, simulation=None, *args, **kwargs
        ):
            flat_ny_masks = {}
            flat_all_null = {}
            sanitized_input = input_dict
            if isinstance(input_dict, dict):
                copied_dict = None
                for vname_f in _NY_TRACKED_TAX_UNIT_VARS:
                    raw_f = input_dict.get(vname_f)
                    if raw_f is None or vname_f not in tax_benefit_system.variables:
                        continue
                    def_val_f = tax_benefit_system.variables[vname_f].default_value
                    if isinstance(raw_f, dict):
                        new_vmap = None
                        for p_f, vals_f in raw_f.items():
                            if isinstance(vals_f, (list, tuple)):
                                mask_f = [x is not None for x in vals_f]
                                flat_ny_masks.setdefault(vname_f, {})[p_f] = mask_f
                                if any(not m for m in mask_f):
                                    if new_vmap is None:
                                        new_vmap = dict(raw_f)
                                    if not any(mask_f):
                                        new_vmap.pop(p_f, None)
                                        flat_all_null.setdefault(vname_f, set()).add(
                                            p_f
                                        )
                                    else:
                                        new_vmap[p_f] = [
                                            def_val_f if x is None else x
                                            for x in vals_f
                                        ]
                        if new_vmap is not None:
                            if copied_dict is None:
                                copied_dict = dict(input_dict)
                            if new_vmap:
                                copied_dict[vname_f] = new_vmap
                            else:
                                copied_dict.pop(vname_f, None)
                    elif isinstance(raw_f, (list, tuple)):
                        mask_f = [x is not None for x in raw_f]
                        if self.default_period is not None:
                            flat_ny_masks.setdefault(vname_f, {})[
                                self.default_period
                            ] = mask_f
                        if any(not m for m in mask_f):
                            if copied_dict is None:
                                copied_dict = dict(input_dict)
                            if not any(mask_f):
                                copied_dict.pop(vname_f, None)
                                if self.default_period is not None:
                                    flat_all_null.setdefault(vname_f, set()).add(
                                        self.default_period
                                    )
                            else:
                                copied_dict[vname_f] = [
                                    def_val_f if x is None else x for x in raw_f
                                ]
                if copied_dict is not None:
                    sanitized_input = copied_dict
            # Flat input skips preprocess_situation, which does this for the rest.
            renamed_input = _enter_flat_inputs_before_response(
                sanitized_input, self.default_period, tax_benefit_system, simulation
            )
            tok_bv = _IN_CSRA_BUILD.set(True)
            try:
                sim = orig_build_vars(
                    self,
                    tax_benefit_system,
                    renamed_input,
                    simulation,
                    *args,
                    **kwargs,
                )
            finally:
                _IN_CSRA_BUILD.reset(tok_bv)
                _CSRA_SENTINEL_PERIOD.set(None)
            if sim is not None:
                sim._ltss_init_done = True
                if flat_ny_masks:
                    try:
                        import numpy as _np_fn
                        from policyengine_core import periods as _pe_fn

                        tu_pop_f = sim.populations.get("tax_unit")
                        if tu_pop_f is not None:
                            tu_ids_f = [str(u) for u in tu_pop_f.ids]
                            sim._ny_base_tu_ids = list(tu_ids_f)
                            tus_hist = {uid: {} for uid in tu_ids_f}
                            flat_periods_rec = {}
                            bn_f = getattr(sim, "branch_name", "default")
                            for vname_f, p_masks in flat_ny_masks.items():
                                h_f = sim.get_holder(vname_f)
                                rec_f = (
                                    set(getattr(h_f, "_ltss_set_inputs", None) or ())
                                    if h_f is not None
                                    else None
                                )
                                seqs_f = (
                                    dict(
                                        getattr(h_f, "_ltss_set_input_seq", None) or {}
                                    )
                                    if h_f is not None
                                    else None
                                )
                                for p_f, raw_m in p_masks.items():
                                    flat_periods_rec.setdefault(vname_f, []).append(
                                        str(p_f)
                                    )
                                    arr_m = _np_fn.asarray(raw_m, dtype=bool)
                                    if len(arr_m) == len(tu_ids_f):
                                        tu_m = arr_m
                                    elif len(arr_m) == sim.persons.count:
                                        tu_m = tu_pop_f.any(arr_m)
                                    else:
                                        continue
                                    for idx_u, uid in enumerate(tu_ids_f):
                                        if bool(tu_m[idx_u]):
                                            tus_hist[uid].setdefault(vname_f, {})[
                                                p_f
                                            ] = True
                                    if h_f is not None:
                                        try:
                                            p_obj_f = _pe_fn.period(p_f)
                                            rec_f.discard((bn_f, p_obj_f))
                                            seqs_f.pop((bn_f, p_obj_f), None)
                                            if p_f in flat_all_null.get(vname_f, ()):
                                                raw_del_f = getattr(
                                                    h_f.delete_arrays,
                                                    "__wrapped__",
                                                    h_f.delete_arrays,
                                                )
                                                raw_del_f(
                                                    h_f, p_obj_f, branch_name=bn_f
                                                )
                                        except Exception:
                                            pass
                                if h_f is not None:
                                    h_f._ltss_set_inputs = frozenset(rec_f)
                                    h_f._ltss_set_input_seq = seqs_f
                            seq_f = _next_ny_prov_seq()
                            sim._ltss_builder_seq = seq_f
                            prev_h_f = getattr(sim, "_ltss_builder_history", None)
                            hist_f = (
                                list(prev_h_f) if isinstance(prev_h_f, list) else []
                            )
                            new_f_entry = (
                                {
                                    "tax_units": tus_hist,
                                    "_base_tu_ids": list(tu_ids_f),
                                    "_flat_periods": flat_periods_rec,
                                },
                                getattr(self, "default_period", None),
                                seq_f,
                                bn_f,
                                {},
                            )
                            if (
                                hist_f
                                and isinstance(hist_f[-1], tuple)
                                and len(hist_f[-1]) >= 5
                                and hist_f[-1][0] == new_f_entry[0]
                                and hist_f[-1][1] == new_f_entry[1]
                                and hist_f[-1][3] == new_f_entry[3]
                                and hist_f[-1][4] == new_f_entry[4]
                            ):
                                hist_f[-1] = new_f_entry
                            else:
                                hist_f.append(new_f_entry)
                            sim._ltss_builder_history = hist_f
                    except Exception:
                        pass
                # Batch 6 R67 P1 #1: Mark every flat-builder LTCI input period
                # as explicit so later Holder.set_input / delete_arrays on July
                # never misclassify an explicit August input as synthetic carry.
                try:
                    import numpy as _np_bv

                    _ltci_h_bv = sim.get_holder(
                        "medicaid_ltss_long_term_care_insurance_income"
                    )
                    _mk_h_bv = sim.get_holder(
                        "medicaid_ltss_ltci_explicit_input_marker"
                    )
                    if _ltci_h_bv is not None and _mk_h_bv is not None:
                        _bn_bv = getattr(sim, "branch_name", "default")
                        _raw_set_bv = orig_h_set_input
                        _mk_in_ps_bv = set(
                            _mk_h_bv.get_input_periods(branch_name=_bn_bv)
                        )
                        for _p_bv in list(
                            _ltci_h_bv.get_input_periods(branch_name=_bn_bv)
                        ):
                            # Preserve caller-supplied explicit marker masks (e.g.
                            # [True, False] on the month OR covering annual period)
                            # rather than overwriting them with all-True.
                            if _p_bv in _mk_in_ps_bv or any(
                                _mp_bv.start <= _p_bv.start
                                and _mp_bv.stop >= _p_bv.stop
                                for _mp_bv in _mk_in_ps_bv
                            ):
                                continue
                            _arr_bv = _ltci_h_bv.get_array(_p_bv, branch_name=_bn_bv)
                            if _arr_bv is not None:
                                _raw_set_bv(
                                    _mk_h_bv,
                                    _p_bv,
                                    _np_bv.ones(_arr_bv.shape, dtype=bool),
                                    branch_name=_bn_bv,
                                )
                except Exception:
                    pass
            return sim

        wrapped_build_from_variables._tracks_ltss_csra_build = True
        SimulationBuilder.build_from_variables = wrapped_build_from_variables

    orig_build_ds = getattr(CoreSimBuild, "build_from_dataset", None)
    if callable(orig_build_ds) and not getattr(
        orig_build_ds, "_tracks_ltss_csra_build", False
    ):

        @wraps(orig_build_ds)
        def wrapped_build_from_dataset(self, *args, **kwargs):
            ds_ny_masks = {}
            ds_is_flat = [False]
            orig_ds_obj = getattr(self, "dataset", None)
            wrapped_ds = None
            if orig_ds_obj is not None and callable(getattr(orig_ds_obj, "load", None)):
                tbs_ds = getattr(self, "tax_benefit_system", None)
                vars_ds = getattr(tbs_ds, "variables", {}) if tbs_ds else {}
                def_p_ds = getattr(orig_ds_obj, "time_period", None) or getattr(
                    self, "default_input_period", None
                )

                class _NySparseDatasetProxy:
                    def __getattr__(self, name):
                        return getattr(orig_ds_obj, name)

                    def load(self):
                        raw_data = orig_ds_obj.load()
                        try:
                            import pandas as _pd_ds
                            from policyengine_core.data import Dataset as _CoreDs

                            if isinstance(raw_data, _pd_ds.DataFrame):
                                ds_is_flat[0] = (
                                    getattr(orig_ds_obj, "data_format", None)
                                    == _CoreDs.FLAT_FILE
                                )
                                df_copy = None
                                for col in list(raw_data.columns):
                                    if "__" in col:
                                        vname_d, p_d = col.split("__", 1)
                                    else:
                                        vname_d, p_d = col, def_p_ds
                                    if (
                                        vname_d not in _NY_TRACKED_TAX_UNIT_VARS
                                        or vname_d not in vars_ds
                                        or p_d is None
                                    ):
                                        continue
                                    col_s = raw_data[col]
                                    na_mask = _pd_ds.isna(col_s)
                                    if bool(na_mask.any()):
                                        exp_list = (~na_mask).tolist()
                                        ds_ny_masks.setdefault(vname_d, {})[
                                            str(p_d)
                                        ] = exp_list
                                        if df_copy is None:
                                            df_copy = raw_data.copy()
                                        if not any(exp_list):
                                            df_copy = df_copy.drop(columns=[col])
                                        else:
                                            def_v_d = vars_ds[vname_d].default_value
                                            df_copy[col] = col_s.astype(object).where(
                                                ~na_mask, def_v_d
                                            )
                                            if vars_ds[vname_d].value_type is bool:
                                                df_copy[col] = df_copy[col].astype(bool)
                                if df_copy is not None:
                                    return df_copy
                        except Exception:
                            pass
                        return raw_data

                wrapped_ds = _NySparseDatasetProxy()
            tok_bd = _IN_CSRA_BUILD.set(True)
            if wrapped_ds is not None:
                self.dataset = wrapped_ds
            try:
                res_ds = orig_build_ds(self, *args, **kwargs)
            finally:
                if wrapped_ds is not None:
                    self.dataset = orig_ds_obj
                _IN_CSRA_BUILD.reset(tok_bd)
                _CSRA_SENTINEL_PERIOD.set(None)
            target_ds_sim = res_ds if res_ds is not None else self
            self._ltss_init_done = True
            if res_ds is not None and res_ds is not self:
                res_ds._ltss_init_done = True
            if ds_ny_masks and target_ds_sim is not None:
                try:
                    import numpy as _np_ds
                    from policyengine_core import periods as _pe_ds

                    tu_pop_d = target_ds_sim.populations.get("tax_unit")
                    if tu_pop_d is not None:
                        tu_ids_d = [str(u) for u in tu_pop_d.ids]
                        target_ds_sim._ny_base_tu_ids = list(tu_ids_d)
                        tus_hist_d = {uid: {} for uid in tu_ids_d}
                        flat_p_d = {}
                        bn_d = getattr(target_ds_sim, "branch_name", "default")
                        for vname_d, p_masks_d in ds_ny_masks.items():
                            h_d = target_ds_sim.get_holder(vname_d)
                            rec_d = (
                                set(getattr(h_d, "_ltss_set_inputs", None) or ())
                                if h_d is not None
                                else None
                            )
                            seqs_d = (
                                dict(getattr(h_d, "_ltss_set_input_seq", None) or {})
                                if h_d is not None
                                else None
                            )
                            for p_d, raw_m_d in p_masks_d.items():
                                flat_p_d.setdefault(vname_d, []).append(str(p_d))
                                arr_m_d = _np_ds.asarray(raw_m_d, dtype=bool)
                                if (
                                    ds_is_flat[0]
                                    and tu_pop_d.count > 0
                                    and len(arr_m_d) == target_ds_sim.persons.count
                                ):
                                    arr_m_d = _np_ds.asarray(
                                        tu_pop_d.value_from_first_person(arr_m_d),
                                        dtype=bool,
                                    )
                                if len(arr_m_d) == len(tu_ids_d):
                                    tu_m_d = arr_m_d
                                elif len(arr_m_d) == target_ds_sim.persons.count:
                                    tu_m_d = tu_pop_d.any(arr_m_d)
                                else:
                                    continue
                                for idx_u, uid in enumerate(tu_ids_d):
                                    if bool(tu_m_d[idx_u]):
                                        tus_hist_d[uid].setdefault(vname_d, {})[p_d] = (
                                            True
                                        )
                                if h_d is not None:
                                    try:
                                        p_obj_d = _pe_ds.period(p_d)
                                        rec_d.discard((bn_d, p_obj_d))
                                        seqs_d.pop((bn_d, p_obj_d), None)
                                    except Exception:
                                        pass
                            if h_d is not None:
                                h_d._ltss_set_inputs = frozenset(rec_d)
                                h_d._ltss_set_input_seq = seqs_d
                        seq_d = _next_ny_prov_seq()
                        target_ds_sim._ltss_builder_seq = seq_d
                        prev_hd = getattr(target_ds_sim, "_ltss_builder_history", None)
                        hist_d = list(prev_hd) if isinstance(prev_hd, list) else []
                        hist_d.append(
                            (
                                {
                                    "tax_units": tus_hist_d,
                                    "_base_tu_ids": list(tu_ids_d),
                                    "_flat_periods": flat_p_d,
                                },
                                getattr(target_ds_sim, "default_input_period", None),
                                seq_d,
                                bn_d,
                                {},
                            )
                        )
                        target_ds_sim._ltss_builder_history = hist_d
                except Exception:
                    pass
            return res_ds

        wrapped_build_from_dataset._tracks_ltss_csra_build = True
        CoreSimBuild.build_from_dataset = wrapped_build_from_dataset

    from policyengine_core.holders.holder import Holder

    orig_get_array = Holder.get_array
    if not getattr(orig_get_array, "_ltss_csra_resolved_cache", False):

        @wraps(orig_get_array)
        def wrapped_get_array(self, period, branch_name="default"):
            if (
                not self.variable.is_neutralized
                and getattr(self.variable, "name", None) == "medicaid_ltss_csra"
            ):
                sim_g = getattr(self, "simulation", None)
                from policyengine_core import periods as pe_periods

                p_key = (
                    pe_periods.period(period)
                    if not isinstance(period, pe_periods.Period)
                    else period
                )
                rcache = (
                    getattr(sim_g, "_ltss_csra_resolved_cache", None)
                    if sim_g is not None
                    else None
                )
                if isinstance(rcache, dict) and rcache:
                    entry = rcache.get((id(self), branch_name, p_key))
                    if entry is not None:
                        cached_epoch, cached_branch, cached_arr = entry
                        cur_epoch = (
                            getattr(sim_g, "_input_epoch", None),
                            getattr(sim_g, "_inputs_set", None),
                            getattr(sim_g, "_ltss_csra_del_epoch", 0),
                        )
                        bs_fn = getattr(self, "_branch_storing", None)
                        cur_branch = (
                            bs_fn(p_key, branch_name) if callable(bs_fn) else None
                        )
                        if cached_epoch == cur_epoch and cur_branch == cached_branch:
                            return cached_arr
                        rcache.pop((id(self), branch_name, p_key), None)
                if (
                    not _IN_CSRA_CALC.get()
                    and not _IN_CSRA_BUILD.get()
                    and sim_g is not None
                    and getattr(sim_g, "branch_name", "default") == branch_name
                ):
                    raw_arr = orig_get_array(self, p_key, branch_name=branch_name)
                    if raw_arr is not None:
                        try:
                            exp_h = sim_g.get_holder(
                                "medicaid_ltss_csra_explicit_input_marker"
                            )
                            exp_arr = (
                                orig_get_array(exp_h, p_key, branch_name=branch_name)
                                if exp_h is not None
                                else None
                            )
                            if exp_arr is not None:
                                import numpy as _np_ga

                                exp_b = _np_ga.asarray(exp_arr, dtype=bool)
                                if not _np_ga.all(exp_b):
                                    tok_g = _IN_CSRA_CALC.set(True)
                                    try:
                                        return sim_g.calculate(
                                            "medicaid_ltss_csra", p_key
                                        )
                                    finally:
                                        _IN_CSRA_CALC.reset(tok_g)
                        except Exception:
                            pass
                    return raw_arr
            return orig_get_array(self, period, branch_name=branch_name)

        wrapped_get_array._ltss_csra_resolved_cache = True
        Holder.get_array = wrapped_get_array

    _LTSS_SPARSE_MARKER_MAP = {
        "medicaid_ltss_csra": "medicaid_ltss_csra_explicit_input_marker",
        "ar_medicaid_ltss_is_month_of_institutional_entry": "ar_medicaid_ltss_entry_month_explicit_marker",
        "ok_medicaid_ltss_is_month_of_separation_from_parents": "ok_medicaid_ltss_minor_separation_explicit_marker",
        "ky_medicaid_ltss_is_month_of_separation_from_parents": "ky_medicaid_ltss_minor_separation_explicit_marker",
        "ky_medicaid_ltss_is_month_of_institutional_separation": "ky_medicaid_ltss_institutional_separation_explicit_marker",
        "ky_medicaid_ltss_receives_magi_medicaid": "ky_medicaid_ltss_receives_magi_medicaid_explicit_marker",
        "medicaid_ltss_long_term_care_insurance_income": "medicaid_ltss_ltci_explicit_input_marker",
        "medicaid_ltss_is_initial_eligibility_determination": "medicaid_ltss_initial_determination_explicit_marker",
    }

    def _pop_exact_derived_period(dh, p_d, t_bn, all_in_ps):
        """Evict ONLY the exact derived period `p_d` on `t_bn` without touching
        overlapping explicit inputs (on disk or in memory), without modifying
        raw derived=False entries, and without calling `set_input`."""
        if p_d in all_in_ps:
            return
        exact_key = f"{t_bn}:{p_d}"
        mem = getattr(dh, "_memory_storage", None)
        if mem is not None and isinstance(getattr(mem, "_arrays", None), dict):
            if exact_key in mem._arrays:
                is_der_fn = getattr(mem, "is_derived", None)
                is_der_val = (
                    bool(is_der_fn(p_d, t_bn))
                    if callable(is_der_fn)
                    else not (
                        isinstance(getattr(mem, "_inputs", None), set)
                        and exact_key in mem._inputs
                    )
                )
                if is_der_val:
                    stop_sh = getattr(mem, "_stop_sharing", None)
                    if callable(stop_sh):
                        try:
                            stop_sh()
                        except Exception:
                            pass
                    mem._arrays.pop(exact_key, None)
                    for fn_name in (
                        "_stop_sharing_dropped_keys",
                        "_unmark_dropped_keys",
                        "_forget_dropped_numbers",
                    ):
                        fn = getattr(mem, fn_name, None)
                        if callable(fn):
                            try:
                                fn()
                            except Exception:
                                pass
        disk = getattr(dh, "_disk_storage", None)
        if disk is not None and hasattr(disk, "has"):
            try:
                is_der_d = getattr(disk, "is_derived", None)
                if disk.has(p_d, t_bn) and (
                    not callable(is_der_d) or bool(is_der_d(p_d, t_bn))
                ):
                    disk_files = getattr(disk, "_files", None)
                    exact_disk_key = f"{t_bn}_{p_d}"
                    if isinstance(disk_files, dict) and exact_disk_key in disk_files:
                        disk_files.pop(exact_disk_key, None)
                        fn_forget = getattr(disk, "_forget_dropped_keys", None)
                        if callable(fn_forget):
                            fn_forget()
            except Exception:
                pass

    def _invalidate_csra_sim_caches(holder_obj, branch_name="default"):
        sim_i = getattr(holder_obj, "simulation", None)
        if sim_i is None:
            return
        # Collect inherited branch names read-only (because a child branch's
        # cloned Holder._memory_storage may still store derived parent arrays
        # under ancestor branch keys), while ONLY mutating `sim_i`'s own
        # caches and holders — NEVER evicting `parent_branch`'s stored results!
        target_bns = {branch_name}
        cur_s = sim_i
        seen_ids = set()
        while cur_s is not None and id(cur_s) not in seen_ids:
            seen_ids.add(id(cur_s))
            cur_bn = getattr(cur_s, "branch_name", "default")
            if cur_bn is not None:
                target_bns.add(cur_bn)
            cur_s = getattr(cur_s, "parent_branch", None)
        rc = getattr(sim_i, "_ltss_csra_resolved_cache", None)
        if isinstance(rc, dict):
            rc.clear()
        fc = getattr(sim_i, "_fast_cache", None)
        if isinstance(fc, dict):
            fc.clear()
        # Clear any derived-only cached periods across all instantiated LTSS
        # holders ON `sim_i` ONLY (including intermediate countable_income /
        # countable_resources / mmmna / csra / eligibility outputs) using
        # exact-key eviction so overlapping explicit inputs (disk or memory)
        # and ancestor branch objects are NEVER touched or rewritten.
        dep_holders = {}
        for pop_obj in getattr(sim_i, "populations", {}).values():
            for v_k, h_obj in getattr(pop_obj, "_holders", {}).items():
                if "medicaid_ltss" in v_k and h_obj is not None:
                    dep_holders[id(h_obj)] = h_obj
        for dep_v in (
            "monthly_age",
            "age_in_month",
            "is_child_of_medicaid_caretaker",
            "medicaid_ltss_csra",
            "medicaid_ltss_csra_resource_eligible",
            "medicaid_ltss_home_equity_eligible",
            "medicaid_ltss_financial_pathway",
            "medicaid_ltss_countable_income",
            "medicaid_ltss_individual_countable_income",
            "medicaid_ltss_countable_resources",
            "medicaid_ltss_mmmna",
            "is_medicaid_ltss_income_eligible",
            "is_medicaid_ltss_financial_threshold_eligible",
        ):
            try:
                dh = sim_i.get_holder(dep_v)
            except Exception:
                dh = None
            if dh is not None:
                dep_holders[id(dh)] = dh
        for dh in dep_holders.values():
            all_in_ps = set()
            for t_bn in target_bns:
                try:
                    all_in_ps.update(dh.get_input_periods(branch_name=t_bn))
                except Exception:
                    pass
            for t_bn in target_bns:
                try:
                    in_ps = set(dh.get_input_periods(branch_name=t_bn))
                    kn_ps = set(dh.get_known_periods(branch_name=t_bn))
                except Exception:
                    continue
                to_del = kn_ps - in_ps - all_in_ps
                if not to_del:
                    continue
                for p_d in to_del:
                    _pop_exact_derived_period(dh, p_d, t_bn, all_in_ps)

    def _drop_unmarked_later_ltci_carry(holder_obj, period, branch_name="default"):
        """On direct Holder.set_input / Holder.delete_arrays for LTCI, drop any
        later-period arrays synthesized by Core carry-forward (whose explicit
        marker is absent or all-False) so August+ recalculates from the updated
        or deleted July input."""
        if (
            getattr(getattr(holder_obj, "variable", None), "name", None)
            != "medicaid_ltss_long_term_care_insurance_income"
        ):
            return
        sim_l = getattr(holder_obj, "simulation", None)
        if sim_l is None:
            return
        try:
            import numpy as _np_lc
            from policyengine_core import periods as _pe_lc

            mk_h_l = sim_l.get_holder("medicaid_ltss_ltci_explicit_input_marker")
            src_p_l = _pe_lc.period(period) if period is not None else None
            mk_ps_l = (
                set(mk_h_l.get_input_periods(branch_name=branch_name))
                if mk_h_l is not None
                else set()
            )
            for lp_l in list(holder_obj.get_input_periods(branch_name=branch_name)):
                if src_p_l is not None and lp_l.start <= src_p_l.stop:
                    continue
                lp_has_any_exp = False
                if mk_h_l is not None:
                    if lp_l in mk_ps_l:
                        m_a = mk_h_l.get_array(lp_l, branch_name=branch_name)
                        lp_has_any_exp = m_a is not None and bool(
                            _np_lc.any(_np_lc.asarray(m_a, dtype=bool))
                        )
                    elif lp_l.unit == "month" and lp_l.size == 1:
                        for mp_l in mk_ps_l:
                            if mp_l.start <= lp_l.start and mp_l.stop >= lp_l.stop:
                                m_a = mk_h_l.get_array(mp_l, branch_name=branch_name)
                                if m_a is not None and bool(
                                    _np_lc.any(_np_lc.asarray(m_a, dtype=bool))
                                ):
                                    lp_has_any_exp = True
                                    break
                if not lp_has_any_exp:
                    orig_h_del(holder_obj, lp_l, branch_name=branch_name)
        except Exception:
            pass

    orig_h_set_input = Holder.set_input
    if not getattr(orig_h_set_input, "_ltss_csra_cache_inv", False):

        def _is_noop_h_write(sim_n, h_n, p_n, arr_n, bn_n):
            if sim_n is None or h_n is None:
                return False
            if getattr(h_n.variable, "is_neutralized", False):
                return False
            v_nm = getattr(h_n.variable, "name", None)
            if not isinstance(v_nm, str) or (
                not v_nm.startswith("medicaid_ltss_") and "_medicaid_ltss_" not in v_nm
            ):
                return False
            if v_nm in (
                "medicaid_ltss_csra",
                "medicaid_ltss_is_hospital_inpatient",
                "medicaid_ltss_long_term_care_insurance_income",
                "medicaid_ltss_home_ownership_share",
                "medicaid_ltss_home_ownership_share_numerator",
                "medicaid_ltss_home_ownership_share_denominator",
            ):
                return False
            try:
                import numpy as _np_noop
                from policyengine_core import periods as _pe_noop

                p_o = p_n if isinstance(p_n, _pe_noop.Period) else _pe_noop.period(p_n)
                if p_o not in h_n.get_input_periods(branch_name=bn_n):
                    return False
                prev_v = h_n.get_array(p_o, branch_name=bn_n)
                if prev_v is None:
                    return False
                prev_a = _np_noop.asarray(prev_v)
                new_a = _np_noop.asarray(arr_n)
                if new_a.ndim == 0 and prev_a.ndim > 0:
                    new_a = _np_noop.broadcast_to(new_a, prev_a.shape)
                if prev_a.shape != new_a.shape:
                    return False
                if _np_noop.issubdtype(prev_a.dtype, _np_noop.floating):
                    new_cast = new_a.astype(prev_a.dtype, copy=False)
                    if not _np_noop.array_equal(prev_a, new_cast, equal_nan=True):
                        return False
                    # If float64 has non-zero precision beyond float32, do not
                    # treat as a no-op in case a residual carrier tracks it.
                    if _np_noop.issubdtype(new_a.dtype, _np_noop.floating):
                        arr64 = new_a.astype(_np_noop.float64, copy=False)
                        if not _np_noop.array_equal(
                            arr64, new_cast.astype(_np_noop.float64), equal_nan=True
                        ):
                            return False
                elif not _np_noop.array_equal(prev_a, new_a):
                    return False
                from policyengine_us.tools.ltss_inputs import (
                    LTSS_EXPLICIT_MARKER_MAP as _LTSS_EM_NOOP,
                    LTSS_PRECISION_MAP as _LTSS_PM_NOOP,
                    _compute_residual_f32 as _calc_res_noop,
                )

                if v_nm in _LTSS_PM_NOOP:
                    res_h = sim_n.get_holder(_LTSS_PM_NOOP[v_nm])
                    prev_lo = (
                        res_h.get_array(p_o, branch_name=bn_n)
                        if res_h is not None
                        and p_o in res_h.get_input_periods(branch_name=bn_n)
                        else None
                    )
                    if prev_lo is None:
                        return False
                    new_lo = _calc_res_noop(new_a)
                    if not _np_noop.array_equal(
                        _np_noop.asarray(prev_lo),
                        _np_noop.asarray(new_lo),
                        equal_nan=True,
                    ):
                        return False
                for mk_nm in (
                    _LTSS_SPARSE_MARKER_MAP.get(v_nm),
                    _LTSS_EM_NOOP.get(v_nm),
                ):
                    if (
                        mk_nm is not None
                        and mk_nm in sim_n.tax_benefit_system.variables
                    ):
                        mk_h = sim_n.get_holder(mk_nm)
                        if mk_h is None or p_o not in mk_h.get_input_periods(
                            branch_name=bn_n
                        ):
                            return False
                        mk_a = mk_h.get_array(p_o, branch_name=bn_n)
                        if mk_a is None or not bool(
                            _np_noop.all(_np_noop.asarray(mk_a, dtype=bool))
                        ):
                            return False
                return True
            except Exception:
                return False

        @wraps(orig_h_set_input)
        def wrapped_h_set_input(self, period, array, branch_name="default"):
            v_name_s = getattr(self.variable, "name", None)
            sim_s = getattr(self, "simulation", None)
            is_live_rt = (
                not _IN_CSRA_BUILD.get()
                and sim_s is not None
                and (
                    getattr(sim_s, "_ltss_init_done", False)
                    or getattr(sim_s, "parent_branch", None) is not None
                )
            )
            is_noop_h = is_live_rt and _is_noop_h_write(
                sim_s, self, period, array, branch_name
            )
            _NY_EXPLICIT_PROVENANCE_VARS = (
                "spouse_separate_adjusted_gross_income",
                "spouse_separate_tax_unit_size",
                "ny_tax_unit_is_required_to_file",
                "ny_itemizes",
                "ny_elects_tuition_credit_when_itemizing",
                "ny_yonkers_income_tax",
                "separate_filer_itemizes",
                "tax_unit_itemizes",
            )
            _is_ny_prov_var = (
                is_live_rt
                and v_name_s in _NY_EXPLICIT_PROVENANCE_VARS
                and period is not None
                and not getattr(self.variable, "is_neutralized", False)
            )
            _ny_before_arrs = None
            _ny_before_seq = None
            if _is_ny_prov_var:
                try:
                    from policyengine_core.holders.helpers import (
                        get_stored_input as _ny_gsi,
                    )

                    _ny_before_arrs = {
                        _p_b: _ny_gsi(self, _p_b, branch_name)
                        for _p_b in self.get_input_periods(branch_name=branch_name)
                    }
                    _ms = getattr(self, "_memory_storage", None)
                    _ny_before_seq = (
                        dict(getattr(_ms, "_sequence_numbers", ()))
                        if _ms is not None
                        else {}
                    )
                except Exception:
                    _ny_before_arrs = {}
                    _ny_before_seq = {}
            _handled_sparse_alias_write = False
            _ny_written_periods = []
            if (
                _is_ny_prov_var
                and sim_s is not None
                and self.variable.set_input is not None
            ):
                from policyengine_core import periods as _pe_al
                from policyengine_core.holders import Holder as _AlScratchHolder
                from policyengine_core.holders.helpers import (
                    get_stored_input as _al_gsi,
                )
                from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                    _expand_annual_alias_years as _al_exp_years,
                    _tax_unit_explicit_input_mask as _al_exp_mask,
                )
                import numpy as _np_al

                _p_al = None
                try:
                    _p_al = _pe_al.period(period)
                except Exception:
                    _p_al = None
                _tu_al = sim_s.populations.get("tax_unit")
                if (
                    _p_al is not None
                    and _p_al.unit != self.variable.definition_period
                    and _tu_al is not None
                    and _tu_al.count > 1
                    and not getattr(sim_s, "_read_only", False)
                ):
                    _alias_yrs = _al_exp_years(_p_al)
                    _arr_al = _np_al.asarray(array)
                    if (
                        _alias_yrs
                        and _arr_al.ndim == 1
                        and len(_arr_al) == _tu_al.count
                    ):
                        _yr_exp_masks = {}
                        _yr_existing = {}
                        _has_partial_omitted = False
                        for _yr_p in _alias_yrs:
                            _ex_a = _al_gsi(self, _yr_p, branch_name)
                            if _ex_a is not None and len(_ex_a) == _tu_al.count:
                                _em = _al_exp_mask(
                                    _tu_al,
                                    v_name_s,
                                    _yr_p,
                                    storage_branch=branch_name,
                                )
                                if not _em.all():
                                    _has_partial_omitted = True
                                _yr_exp_masks[_yr_p] = _em
                                _yr_existing[_yr_p] = _np_al.asarray(_ex_a)
                        if _has_partial_omitted:
                            _out_by_yr = {}
                            for _ri in range(_tu_al.count):
                                _sc_h = _AlScratchHolder(self.variable, self.population)
                                for _yr_p, _ex_a in _yr_existing.items():
                                    if bool(_yr_exp_masks[_yr_p][_ri]):
                                        orig_h_set_input(
                                            _sc_h,
                                            _yr_p,
                                            _np_al.full(
                                                _tu_al.count,
                                                _ex_a[_ri],
                                                dtype=_ex_a.dtype,
                                            ),
                                            branch_name="default",
                                        )
                                orig_h_set_input(
                                    _sc_h,
                                    _p_al,
                                    _np_al.full(
                                        _tu_al.count,
                                        _arr_al[_ri],
                                        dtype=_arr_al.dtype,
                                    ),
                                    branch_name="default",
                                )
                                for _yr_out in _sc_h.get_input_periods("default"):
                                    _v_out = _al_gsi(_sc_h, _yr_out, "default")
                                    if _v_out is None:
                                        continue
                                    if _yr_out not in _out_by_yr:
                                        _base_a = (
                                            _yr_existing[_yr_out].copy()
                                            if _yr_out in _yr_existing
                                            else self.variable.default_array(
                                                _tu_al.count
                                            )
                                        )
                                        if (
                                            _v_out.dtype != _base_a.dtype
                                            and _v_out.dtype == _np_al.float64
                                        ):
                                            _base_a = _base_a.astype(_np_al.float64)
                                        _out_by_yr[_yr_out] = _base_a
                                    _out_by_yr[_yr_out][_ri] = _v_out[_ri]
                            res = None
                            for _yr_out, _m_arr in _out_by_yr.items():
                                res = orig_h_set_input(
                                    self, _yr_out, _m_arr, branch_name=branch_name
                                )
                                _ny_written_periods.append(_yr_out)
                            _handled_sparse_alias_write = True
            if not _handled_sparse_alias_write:
                res = orig_h_set_input(self, period, array, branch_name=branch_name)
            # Batch 6 R60 P2 #2: an ignored write to a neutralized variable
            # must NEVER mutate explicit markers, _ltss_set_inputs, or _inputs_set.
            if getattr(self.variable, "is_neutralized", False):
                return res
            _ny_new_prov = False
            if _is_ny_prov_var:
                try:
                    from policyengine_core.holders.helpers import (
                        get_stored_input as _ny_gsi,
                    )

                    _ms_a = getattr(self, "_memory_storage", None)
                    _ny_after_seq = (
                        getattr(_ms_a, "_sequence_numbers", {})
                        if _ms_a is not None
                        else {}
                    )
                    if not _handled_sparse_alias_write:
                        for _p_a in self.get_input_periods(branch_name=branch_name):
                            _arr_a = _ny_gsi(self, _p_a, branch_name)
                            _skey = f"{branch_name}:{_p_a}"
                            if (
                                _p_a not in _ny_before_arrs
                                or _arr_a is not _ny_before_arrs[_p_a]
                                or _ny_after_seq.get(_skey) != _ny_before_seq.get(_skey)
                            ):
                                _ny_written_periods.append(_p_a)
                    if not _ny_written_periods and is_noop_h:
                        from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                            _expand_annual_alias_years as _ny_exp_years,
                        )

                        _in_ps_set = set(
                            self.get_input_periods(branch_name=branch_name)
                        )
                        for _p_alias in _ny_exp_years(period):
                            if _p_alias in _in_ps_set:
                                _ny_written_periods.append(_p_alias)
                    _rec_ny = getattr(self, "_ltss_set_inputs", None) or ()
                    _live_seqs_ny = getattr(self, "_ltss_set_input_seq", None) or {}
                    _sim_bseq = getattr(sim_s, "_ltss_builder_seq", -1)
                    _ny_new_prov = any(
                        (branch_name, _pw) not in _rec_ny
                        or _live_seqs_ny.get((branch_name, _pw), -1) < _sim_bseq
                        for _pw in _ny_written_periods
                    )
                except Exception:
                    pass
            if is_noop_h and not _ny_new_prov:
                return res
            if is_live_rt:
                # Batch 6 R60 P2 #4 & R66 P2 #1: direct Holder.set_input writes on
                # age, pregnancy, ABD, or LTSS inputs must record _ltss_set_inputs
                # identically to Simulation.set_input and clear stale derived caches.
                # For NY sparse-explicit vars, record ONLY surviving annual periods
                # actually written by Core (never ignored aliases or raw spans).
                try:
                    _rec_h = getattr(self, "_ltss_set_inputs", None)
                    _base_rec = frozenset(_rec_h) if _rec_h is not None else frozenset()
                    _seq_map_h = getattr(self, "_ltss_set_input_seq", None)
                    _new_seq_map = (
                        dict(_seq_map_h) if isinstance(_seq_map_h, dict) else {}
                    )
                    if _is_ny_prov_var:
                        if _ny_written_periods:
                            _seq_now = _next_ny_prov_seq()
                            self._ltss_set_inputs = _base_rec | {
                                (branch_name, _pw) for _pw in _ny_written_periods
                            }
                            for _pw in _ny_written_periods:
                                _new_seq_map[(branch_name, _pw)] = _seq_now
                            self._ltss_set_input_seq = _new_seq_map
                    else:
                        from policyengine_core import periods as _pe_h_set

                        _p_h_set = _pe_h_set.period(period)
                        self._ltss_set_inputs = _base_rec | {(branch_name, _p_h_set)}
                        _new_seq_map[(branch_name, _p_h_set)] = _next_ny_prov_seq()
                        self._ltss_set_input_seq = _new_seq_map
                except Exception:
                    pass
                if _ny_new_prov and sim_s is not None:
                    try:
                        sim_s.drop_computed_arrays()
                    except Exception:
                        pass
                if v_name_s in (
                    "is_ssi_aged_blind_disabled",
                    "is_in_foster_care",
                    "is_child_of_medicaid_caretaker",
                    "current_pregnancy_month",
                    "pregnant_months",
                    "medicaid_ltss_pregnancy_months",
                    "is_pregnant",
                    "monthly_age",
                ):
                    _invalidate_csra_sim_caches(self, branch_name=branch_name)
                elif v_name_s in (
                    "age",
                    "birth_year",
                    "social_security_birth_month",
                    "social_security_birth_day",
                ):
                    # Evict derived monthly_age and final pathway/eligibility
                    # outputs on direct Holder.set_input(age/birth_year) without
                    # prematurely clearing unrelated income-holder derived caches
                    # before Simulation.set_input's own disk-preserving cleanup.
                    _fc_a = getattr(sim_s, "_fast_cache", None)
                    if isinstance(_fc_a, dict):
                        _fc_a.clear()
                    _bns_a = {branch_name, getattr(sim_s, "branch_name", "default")}
                    _anc_a = sim_s
                    _seen_anc_a = set()
                    while _anc_a is not None and id(_anc_a) not in _seen_anc_a:
                        _seen_anc_a.add(id(_anc_a))
                        _abn_a = getattr(_anc_a, "branch_name", None)
                        if _abn_a is not None:
                            _bns_a.add(_abn_a)
                        _anc_a = getattr(_anc_a, "parent_branch", None)
                    for _dv_a in (
                        "age",
                        "birth_year",
                        "social_security_birth_month",
                        "social_security_birth_day",
                        "monthly_age",
                        "age_in_month",
                        "is_aged",
                        "is_ssi_aged",
                        "is_ssi_disabled",
                        "is_ssi_aged_blind_disabled",
                        "is_child_of_medicaid_caretaker",
                        "is_medicaid_aged_blind_disabled",
                        "medicaid_ltss_financial_pathway",
                        "is_medicaid_ltss_income_eligible",
                        "medicaid_ltss_csra_resource_eligible",
                        "medicaid_ltss_home_equity_eligible",
                        "is_medicaid_ltss_financial_threshold_eligible",
                    ):
                        try:
                            _dh_a = sim_s.get_holder(_dv_a)
                        except Exception:
                            _dh_a = None
                        if _dh_a is None:
                            continue
                        _in_a = set()
                        for _bn_i in _bns_a:
                            try:
                                _in_a.update(_dh_a.get_input_periods(branch_name=_bn_i))
                            except Exception:
                                pass
                        for _bn_i in _bns_a:
                            try:
                                _kn_a = set(_dh_a.get_known_periods(branch_name=_bn_i))
                            except Exception:
                                continue
                            for _pd_a in _kn_a - _in_a:
                                _pop_exact_derived_period(_dh_a, _pd_a, _bn_i, _in_a)
            marker_v_s = _LTSS_SPARSE_MARKER_MAP.get(v_name_s)
            if marker_v_s is not None:
                # Batch 6 R60 P2 #3 & R64 P2 #3: only synthesize all-True
                # explicit marker on live post-init writes (never during flat
                # dataset or variable-map loading, regardless of input key
                # order) for ALL sparse LTSS flags (including CSRA and KY/OK/AR
                # timing markers).
                if is_live_rt:
                    try:
                        exp_h_s = sim_s.get_holder(marker_v_s)
                        if exp_h_s is not None and not exp_h_s.variable.is_neutralized:
                            import numpy as _np_set

                            orig_h_set_input(
                                exp_h_s,
                                period,
                                _np_set.ones(self.population.count, dtype=bool),
                                branch_name=branch_name,
                            )
                    except Exception:
                        pass
                    _drop_unmarked_later_ltci_carry(
                        self, period, branch_name=branch_name
                    )
                _invalidate_csra_sim_caches(self, branch_name=branch_name)
            elif isinstance(v_name_s, str) and (
                v_name_s.startswith("medicaid_ltss_") or "_medicaid_ltss_" in v_name_s
            ):
                _invalidate_csra_sim_caches(self, branch_name=branch_name)
            return res

        wrapped_h_set_input._ltss_csra_cache_inv = True
        Holder.set_input = wrapped_h_set_input

    orig_h_del = Holder.delete_arrays
    if not getattr(orig_h_del, "_ltss_csra_cache_inv", False):

        @wraps(orig_h_del)
        def wrapped_h_del(self, period=None, *args, **kwargs):
            res = orig_h_del(self, period, *args, **kwargs)
            bn_d = args[0] if len(args) >= 1 else kwargs.get("branch_name", "default")
            if getattr(self.variable, "name", None) in _NY_TRACKED_TAX_UNIT_VARS:
                try:
                    _del_p_ev = None
                    if period is not None:
                        from policyengine_core import periods as _pe_h_del_ev

                        _del_p_ev = _pe_h_del_ev.period(period)
                    _del_map = getattr(self, "_ltss_del_events", None)
                    _new_del_map = dict(_del_map) if isinstance(_del_map, dict) else {}
                    _new_del_map[(bn_d, _del_p_ev)] = _next_ny_prov_seq()
                    self._ltss_del_events = _new_del_map
                except Exception:
                    pass
            # Batch 6 R70 P2 #2: discard deleted (branch, period) entries from
            # _ltss_set_inputs so deleting a named-branch ABD override restores
            # sparse parent/root eligibility instead of treating it as explicit.
            _rec_d = getattr(self, "_ltss_set_inputs", None)
            if _rec_d:
                try:
                    if period is None:
                        self._ltss_set_inputs = frozenset(
                            e for e in _rec_d if e[0] != bn_d
                        )
                    else:
                        from policyengine_core import periods as _pe_h_del

                        _p_h_del = _pe_h_del.period(period)
                        _surviving_in = set(self.get_input_periods(branch_name=bn_d))
                        self._ltss_set_inputs = frozenset(
                            e
                            for e in _rec_d
                            if not (
                                e[0] == bn_d
                                and (
                                    (
                                        e[1].start >= _p_h_del.start
                                        and e[1].stop <= _p_h_del.stop
                                    )
                                    or (
                                        e[1].start <= _p_h_del.stop
                                        and e[1].stop >= _p_h_del.start
                                        and e[1] not in _surviving_in
                                    )
                                )
                            )
                        )
                    _seq_d = getattr(self, "_ltss_set_input_seq", None)
                    if isinstance(_seq_d, dict) and _seq_d:
                        _kept_rec = getattr(self, "_ltss_set_inputs", None) or ()
                        self._ltss_set_input_seq = {
                            k: v for k, v in _seq_d.items() if k in _kept_rec
                        }
                except Exception:
                    pass
            sim_d = getattr(self, "simulation", None)
            if sim_d is not None:
                # Batch 6 R60 P2 #1: bump _ltss_csra_del_epoch and clear
                # _ltss_csra_resolved_cache on ANY holder deletion (e.g.,
                # deleting a snapshot cents override to expose a dollar snapshot)
                # so clones never inherit stale resolved CSRA arrays.
                sim_d._ltss_csra_del_epoch = (
                    getattr(sim_d, "_ltss_csra_del_epoch", 0) + 1
                )
                rc_d = getattr(sim_d, "_ltss_csra_resolved_cache", None)
                if isinstance(rc_d, dict) and rc_d:
                    rc_d.clear()
            v_name_d = getattr(self.variable, "name", None)
            marker_v_d = _LTSS_SPARSE_MARKER_MAP.get(v_name_d)
            if marker_v_d is not None:
                _drop_unmarked_later_ltci_carry(self, period, branch_name=bn_d)
                try:
                    exp_h_d = (
                        sim_d.get_holder(marker_v_d) if sim_d is not None else None
                    )
                    if exp_h_d is not None:
                        orig_h_del(exp_h_d, period, branch_name=bn_d)
                except Exception:
                    pass
                _invalidate_csra_sim_caches(self, branch_name=bn_d)
            elif v_name_d in (
                "is_ssi_aged_blind_disabled",
                "is_in_foster_care",
                "is_child_of_medicaid_caretaker",
                "current_pregnancy_month",
                "pregnant_months",
                "medicaid_ltss_pregnancy_months",
                "is_pregnant",
                "monthly_age",
                "age",
                "birth_year",
                "social_security_birth_month",
                "social_security_birth_day",
            ) or (
                isinstance(v_name_d, str)
                and (
                    v_name_d.startswith("medicaid_ltss_")
                    or "_medicaid_ltss_" in v_name_d
                )
            ):
                if (
                    v_name_d
                    in (
                        "age",
                        "birth_year",
                        "social_security_birth_month",
                        "social_security_birth_day",
                    )
                    and sim_d is not None
                ):
                    _bns_da = {bn_d, getattr(sim_d, "branch_name", "default")}
                    _anc_da = sim_d
                    _seen_anc_da = set()
                    while _anc_da is not None and id(_anc_da) not in _seen_anc_da:
                        _seen_anc_da.add(id(_anc_da))
                        _abn_da = getattr(_anc_da, "branch_name", None)
                        if _abn_da is not None:
                            _bns_da.add(_abn_da)
                        _anc_da = getattr(_anc_da, "parent_branch", None)
                    for _dv_da in (
                        "age",
                        "birth_year",
                        "social_security_birth_month",
                        "social_security_birth_day",
                        "monthly_age",
                        "age_in_month",
                        "is_aged",
                        "is_ssi_aged",
                        "is_ssi_disabled",
                        "is_ssi_aged_blind_disabled",
                        "is_child_of_medicaid_caretaker",
                        "is_medicaid_aged_blind_disabled",
                    ):
                        try:
                            _dh_da = sim_d.get_holder(_dv_da)
                        except Exception:
                            _dh_da = None
                        if _dh_da is None:
                            continue
                        _in_da = set()
                        for _bn_i in _bns_da:
                            try:
                                _in_da.update(
                                    _dh_da.get_input_periods(branch_name=_bn_i)
                                )
                            except Exception:
                                pass
                        for _bn_i in _bns_da:
                            try:
                                _kn_da = set(
                                    _dh_da.get_known_periods(branch_name=_bn_i)
                                )
                            except Exception:
                                continue
                            for _pd_da in _kn_da - _in_da:
                                _pop_exact_derived_period(_dh_da, _pd_da, _bn_i, _in_da)
                _invalidate_csra_sim_caches(self, branch_name=bn_d)
            return res

        wrapped_h_del._ltss_csra_cache_inv = True
        Holder.delete_arrays = wrapped_h_del

    from policyengine_core.simulations.simulation import Simulation as CoreSimClone

    orig_sim_calc_priv = getattr(CoreSimClone, "_calculate", None)
    if callable(orig_sim_calc_priv) and not getattr(
        orig_sim_calc_priv, "_tracks_ltss_csra_calc", False
    ):

        @wraps(orig_sim_calc_priv)
        def wrapped_sim_calc_priv(self, *args, **kwargs):
            tok_c = _IN_CSRA_CALC.set(True)
            try:
                return orig_sim_calc_priv(self, *args, **kwargs)
            finally:
                _IN_CSRA_CALC.reset(tok_c)

        wrapped_sim_calc_priv._tracks_ltss_csra_calc = True
        CoreSimClone._calculate = wrapped_sim_calc_priv

    orig_sim_clone = CoreSimClone.clone
    if not getattr(orig_sim_clone, "_clones_ltss_csra_resolved_cache", False):

        @wraps(orig_sim_clone)
        def wrapped_sim_clone(self, *args, **kwargs):
            cloned = orig_sim_clone(self, *args, **kwargs)
            src_rc = getattr(self, "_ltss_csra_resolved_cache", None)
            new_rc = {}
            if isinstance(src_rc, dict) and src_rc:
                src_h = None
                dst_h = None
                try:
                    src_h = self.get_holder("medicaid_ltss_csra")
                    dst_h = cloned.get_holder("medicaid_ltss_csra")
                except Exception:
                    pass
                if src_h is not None and dst_h is not None:
                    src_hid = id(src_h)
                    dst_hid = id(dst_h)
                    src_epoch = (
                        getattr(self, "_input_epoch", None),
                        getattr(self, "_inputs_set", None),
                        getattr(self, "_ltss_csra_del_epoch", 0),
                    )
                    dst_epoch = (
                        getattr(cloned, "_input_epoch", None),
                        getattr(cloned, "_inputs_set", None),
                        getattr(cloned, "_ltss_csra_del_epoch", 0),
                    )
                    bs_src = getattr(src_h, "_branch_storing", None)
                    bs_dst = getattr(dst_h, "_branch_storing", None)
                    for (hid, bn_c, pk_c), (
                        entry_epoch,
                        entry_bs,
                        arr_c,
                    ) in src_rc.items():
                        if hid != src_hid:
                            continue
                        if entry_epoch != src_epoch:
                            continue
                        if callable(bs_src) and bs_src(pk_c, bn_c) != entry_bs:
                            continue
                        import numpy as _np_csra

                        arr_cp = _np_csra.array(arr_c, copy=True)
                        arr_cp.setflags(write=False)
                        new_rc[(dst_hid, bn_c, pk_c)] = (
                            dst_epoch,
                            bs_dst(pk_c, bn_c) if callable(bs_dst) else None,
                            arr_cp,
                        )
            cloned._ltss_csra_resolved_cache = new_rc
            return cloned

        wrapped_sim_clone._clones_ltss_csra_resolved_cache = True
        CoreSimClone.clone = wrapped_sim_clone

    orig_expand = SimulationBuilder.expand_axes
    if getattr(orig_expand, "_reconciles_ltci_multidim", False):
        return

    @wraps(orig_expand)
    def wrapped_expand_axes(self, *args, **kwargs):
        pending_payload = _PENDING_LTCI_MULTIDIM.get()
        sentinel_p = _CSRA_SENTINEL_PERIOD.get()
        if pending_payload is None:
            result_np = orig_expand(self, *args, **kwargs)
            if sentinel_p is not None:
                _CSRA_SENTINEL_PERIOD.set(None)
                _csra_ph = self.input_buffer.get(
                    "medicaid_ltss_va_aid_and_attendance_income"
                )
                if isinstance(_csra_ph, dict) and sentinel_p in _csra_ph:
                    _csra_ph.pop(sentinel_p, None)
                    if not _csra_ph:
                        self.input_buffer.pop(
                            "medicaid_ltss_va_aid_and_attendance_income", None
                        )
            return result_np
        _PENDING_LTCI_MULTIDIM.set(None)
        expected_sig, pending = pending_payload
        result = orig_expand(self, *args, **kwargs)
        if sentinel_p is not None:
            _CSRA_SENTINEL_PERIOD.set(None)
            _csra_ph2 = self.input_buffer.get(
                "medicaid_ltss_va_aid_and_attendance_income"
            )
            if isinstance(_csra_ph2, dict) and sentinel_p in _csra_ph2:
                _csra_ph2.pop(sentinel_p, None)
                if not _csra_ph2:
                    self.input_buffer.pop(
                        "medicaid_ltss_va_aid_and_attendance_income", None
                    )
        import numpy as np

        ltci_key = "medicaid_ltss_long_term_care_insurance_income"
        marker_key = "medicaid_ltss_ltci_explicit_input_marker"
        if ltci_key not in getattr(self, "variable_entities", {}):
            return result
        axes = getattr(self, "axes", None) or []
        entity = self.get_variable_entity(ltci_key)
        step = int(self.entity_counts[entity.plural])
        actual_sig = (
            len(axes),
            tuple(int(dim[0]["count"]) for dim in axes if dim),
            step,
        )
        if actual_sig != expected_sig:
            return result
        cell_count = 1
        for dim in axes:
            if dim:
                cell_count *= int(dim[0]["count"])
        variable = entity.get_variable(ltci_key)
        has_marker = entity.get_variable(marker_key) is not None
        if len(axes) > 1:
            linspaces = [
                np.linspace(0, int(dim[0]["count"]) - 1, num=int(dim[0]["count"]))
                for dim in axes
            ]
            meshes = [m.reshape(cell_count) for m in np.meshgrid(*linspaces)]
        else:
            meshes = [np.arange(cell_count, dtype=np.float64)]

        def _eval_axis_grid(dim_i, ax_min, ax_max, ax_cnt):
            if ax_cnt <= 1:
                return np.full(cell_count, float(ax_min), dtype=np.float64)
            return float(ax_min) + meshes[dim_i] * (
                float(ax_max) - float(ax_min)
            ) / float(ax_cnt - 1)

        cleanup_sentinels = []
        for entry in pending:
            if entry[0] == "cleanup_sentinel":
                cleanup_sentinels.append(entry[1])
                continue
            if entry[0] == "check_consistent":
                _, p_idx_chk, po_chk, spec_chk, cov_chk = entry
                if spec_chk[0] == "static":
                    exp_vals = np.full(cell_count, float(spec_chk[1]), dtype=np.float64)
                else:
                    _, d_chk, mn_chk, mx_chk, cnt_chk = spec_chk
                    exp_vals = _eval_axis_grid(d_chk, mn_chk, mx_chk, cnt_chk)
                cov_sum_chk = np.zeros(cell_count, dtype=np.float64)
                for mp_chk in cov_chk:
                    arr_chk = self.get_input(ltci_key, str(mp_chk))
                    if arr_chk is None:
                        continue
                    if arr_chk.size == step:
                        cov_sum_chk += float(arr_chk[p_idx_chk])
                    else:
                        cov_sum_chk += np.asarray(
                            arr_chk[p_idx_chk::step], dtype=np.float64
                        )
                if not np.all(np.abs(exp_vals - cov_sum_chk) <= 1e-3):
                    raise ValueError(
                        f"Inconsistent input: variable {ltci_key} has already been set for all months contained in period {po_chk}, and value {exp_vals} provided for {po_chk} doesn't match the total ({cov_sum_chk})."
                    )
                continue
            if entry[0] == "synth_carry":
                _, p_idx_c, win_src, dst_mp, factor_c = entry
                src_kind = win_src[0]
                if src_kind == "buffer_month":
                    src_arr = self.get_input(ltci_key, str(win_src[1]))
                    if src_arr is None:
                        continue
                    if src_arr.size == step:
                        src_vals = np.full(
                            cell_count, float(src_arr[p_idx_c]), dtype=np.float64
                        )
                    else:
                        src_vals = np.asarray(src_arr[p_idx_c::step], dtype=np.float64)
                elif src_kind in ("axis_1mo", "axis_raw"):
                    dim_c, mn_c, mx_c, cnt_c = win_src[1]
                    src_vals = _eval_axis_grid(dim_c, mn_c, mx_c, cnt_c)
                elif src_kind == "axis_div":
                    dim_c, mn_c, mx_c, cnt_c, cov_c, n_rem_c = win_src[1]
                    ann_vals = _eval_axis_grid(dim_c, mn_c, mx_c, cnt_c)
                    cov_sum_c = np.zeros(cell_count, dtype=np.float64)
                    for mp_c in cov_c:
                        c_arr = self.get_input(ltci_key, str(mp_c))
                        if c_arr is None:
                            continue
                        if c_arr.size == step:
                            cov_sum_c += float(c_arr[p_idx_c])
                        else:
                            cov_sum_c += np.asarray(
                                c_arr[p_idx_c::step], dtype=np.float64
                            )
                    src_vals = (ann_vals - cov_sum_c) / float(n_rem_c)
                else:
                    continue
                carried_vals = src_vals * float(factor_c)
                dst_str = str(dst_mp)
                dst_arr = self.get_input(ltci_key, dst_str)
                if dst_arr is None:
                    dst_arr = variable.default_array(cell_count * step)
                else:
                    dst_arr = np.array(dst_arr, copy=True)
                    if dst_arr.size == step:
                        dst_arr = np.tile(dst_arr, cell_count)
                dst_arr[p_idx_c::step] = carried_vals.astype(dst_arr.dtype)
                self.input_buffer.setdefault(ltci_key, {})[dst_str] = dst_arr
                if has_marker:
                    m_arr = self.get_input(marker_key, dst_str)
                    if m_arr is not None:
                        if m_arr.size == step:
                            m_arr = np.tile(m_arr, cell_count)
                        else:
                            m_arr = np.array(m_arr, copy=True)
                        m_arr[p_idx_c::step] = False
                        self.input_buffer.setdefault(marker_key, {})[dst_str] = m_arr
                continue
            p_idx, _yp, annual_spec, covered_months, rem_months = entry
            if not rem_months:
                continue
            if annual_spec[0] == "static":
                annual_vals = np.full(
                    cell_count, float(annual_spec[1]), dtype=np.float64
                )
            else:
                _, dim_i, ax_min, ax_max, ax_cnt = annual_spec
                annual_vals = _eval_axis_grid(dim_i, ax_min, ax_max, ax_cnt)
            covered_sum = np.zeros(cell_count, dtype=np.float64)
            for mp in covered_months:
                arr = self.get_input(ltci_key, str(mp))
                if arr is None:
                    continue
                if arr.size == step:
                    covered_sum += float(arr[p_idx])
                else:
                    covered_sum += np.asarray(arr[p_idx::step], dtype=np.float64)
            rem_vals = (annual_vals - covered_sum) / float(len(rem_months))
            for rm in rem_months:
                rm_str = str(rm)
                arr = self.get_input(ltci_key, rm_str)
                if arr is None:
                    arr = variable.default_array(cell_count * step)
                elif arr.size == step:
                    arr = np.tile(arr, cell_count)
                else:
                    arr = np.array(arr, copy=True)
                arr[p_idx::step] = rem_vals.astype(arr.dtype)
                self.input_buffer.setdefault(ltci_key, {})[rm_str] = arr
                if has_marker:
                    m_arr = self.get_input(marker_key, rm_str)
                    if m_arr is None:
                        m_arr = np.zeros(cell_count * step, dtype=bool)
                    elif m_arr.size == step:
                        m_arr = np.tile(m_arr, cell_count)
                    else:
                        m_arr = np.array(m_arr, copy=True)
                    m_arr[p_idx::step] = True
                    self.input_buffer.setdefault(marker_key, {})[rm_str] = m_arr
        for sentinel_p in cleanup_sentinels:
            if ltci_key in self.input_buffer:
                self.input_buffer[ltci_key].pop(sentinel_p, None)
                if not self.input_buffer[ltci_key]:
                    self.input_buffer.pop(ltci_key, None)
        return result

    wrapped_expand_axes._reconciles_ltci_multidim = True
    SimulationBuilder.expand_axes = wrapped_expand_axes

    orig_add_val = SimulationBuilder.add_variable_value
    if not getattr(orig_add_val, "_tracks_ny_alias_rows", False):
        from policyengine_core.simulations.simulation_builder import (
            _input_key as _ny_input_key,
        )

        @wraps(orig_add_val)
        def wrapped_add_variable_value(
            self, entity, variable, instance_index, instance_id, period_str, value
        ):
            res = orig_add_val(
                self, entity, variable, instance_index, instance_id, period_str, value
            )
            if value is not None and variable.name in _NY_ALIAS_VARS:
                masks = getattr(self, "_ny_row_masks", None)
                if isinstance(masks, dict):
                    key = _ny_input_key(period_str)
                    masks.setdefault(variable.name, {}).setdefault(key, set()).add(
                        instance_index
                    )
                    orders = getattr(self, "_ny_row_orders", None)
                    if isinstance(orders, dict):
                        row_list = orders.setdefault(variable.name, {}).setdefault(
                            instance_index, []
                        )
                        if key not in row_list:
                            row_list.append(key)
            return res

        wrapped_add_variable_value._tracks_ny_alias_rows = True
        SimulationBuilder.add_variable_value = wrapped_add_variable_value

    def _pad_short_tax_unit_buffers(builder, entity):
        if getattr(entity, "plural", None) != "tax_units":
            return
        n_base_pad = builder.entity_counts.get("tax_units", 0)
        if n_base_pad <= 0:
            return
        import numpy as _np_pad

        var_entities = getattr(builder, "variable_entities", None) or {}
        _axes_src = getattr(builder, "axes", None) or getattr(
            builder, "_ny_pending_axes", None
        )
        _cell_cnt = 1
        if isinstance(_axes_src, (list, tuple)):
            for _grp_p in _axes_src:
                if (
                    isinstance(_grp_p, (list, tuple))
                    and _grp_p
                    and isinstance(_grp_p[0], dict)
                ):
                    _c_p = _grp_p[0].get("count")
                    if (
                        isinstance(_c_p, int)
                        and not isinstance(_c_p, bool)
                        and _c_p >= 1
                    ):
                        _cell_cnt *= _c_p
        _n_total_est = n_base_pad * _cell_cnt
        _has_tracked_pad = any(
            _k_tp in _NY_TRACKED_TAX_UNIT_VARS for _k_tp in builder.input_buffer
        )
        for _v_pad, _buf_pad in list(builder.input_buffer.items()):
            if not isinstance(_buf_pad, dict):
                continue
            _v_ent = var_entities.get(_v_pad)
            if _v_ent is None or getattr(_v_ent, "plural", None) != "tax_units":
                continue
            try:
                _var_pad = entity.get_variable(_v_pad)
            except Exception:
                continue
            _var_ent = getattr(_var_pad, "entity", None)
            if (
                _var_ent is not None
                and getattr(_var_ent, "plural", None) != "tax_units"
            ):
                continue
            for _k_pad, _vals_pad in list(_buf_pad.items()):
                try:
                    _cur_len = len(_vals_pad)
                except TypeError:
                    continue
                if 0 < _cur_len < n_base_pad and (
                    _v_pad in _NY_TRACKED_TAX_UNIT_VARS
                    or (_v_pad == "filing_status" and _has_tracked_pad)
                    or (_n_total_est % _cur_len != 0)
                ):
                    _arr_in = _np_pad.asarray(_vals_pad)
                    if _arr_in.dtype == object:
                        _padded = _np_pad.empty(n_base_pad, dtype=object)
                        _padded[:_cur_len] = _arr_in
                        _padded[_cur_len:] = _var_pad.default_value
                    else:
                        _padded = _var_pad.default_array(n_base_pad)
                        if (
                            isinstance(_padded, _np_pad.ndarray)
                            and _padded.dtype != _arr_in.dtype
                        ):
                            _padded = _np_pad.full(
                                n_base_pad,
                                _var_pad.default_value,
                                dtype=_arr_in.dtype,
                            )
                        _padded[:_cur_len] = _arr_in
                    _buf_pad[_k_pad] = _padded

    orig_add_group = SimulationBuilder.add_group_entity
    if not getattr(orig_add_group, "_pads_short_tax_unit_buffers", False):

        @wraps(orig_add_group)
        def wrapped_add_group_entity(
            self, persons_plural, persons_ids, entity, instances_json
        ):
            res = orig_add_group(
                self, persons_plural, persons_ids, entity, instances_json
            )
            _pad_short_tax_unit_buffers(self, entity)
            return res

        wrapped_add_group_entity._pads_short_tax_unit_buffers = True
        SimulationBuilder.add_group_entity = wrapped_add_group_entity

    orig_finalize = SimulationBuilder.finalize_variables_init
    if not getattr(orig_finalize, "_merges_ny_alias_rows", False):

        @wraps(orig_finalize)
        def wrapped_finalize_variables_init(self, population):
            if population.entity.plural == "tax_units":
                _pad_short_tax_unit_buffers(self, population.entity)
            masks = getattr(self, "_ny_row_masks", None)
            if (
                isinstance(masks, dict)
                and population.entity.plural == "tax_units"
                and getattr(self, "has_axes", False)
            ):
                n_base = self.entity_counts.get("tax_units", 0)
                n_total = self.get_count("tax_units")
                if n_base > 0 and n_total > 0:
                    cell_count = n_total // n_base if n_total % n_base == 0 else 1
                    for _vn, kmap in masks.items():
                        if cell_count > 1:
                            for k_m, r_set in list(kmap.items()):
                                kmap[k_m] = {
                                    c * n_base + idx
                                    for c in range(cell_count)
                                    for idx in r_set
                                }
                    orders = getattr(self, "_ny_row_orders", None)
                    for grp in self.axes:
                        for ax in grp:
                            if (
                                isinstance(ax, dict)
                                and ax.get("name") in _NY_ALIAS_VARS
                            ):
                                ax_name, ax_p, ax_idx = self._axis_target(ax)
                                masks.setdefault(ax_name, {}).setdefault(
                                    ax_p, set()
                                ).update(range(ax_idx, n_total, n_base))
                                if isinstance(orders, dict):
                                    row_list = orders.setdefault(
                                        ax_name, {}
                                    ).setdefault(ax_idx, [])
                                    if ax_p not in row_list:
                                        row_list.append(ax_p)
            _merge_mixed_ny_alias_buffers(self, population)
            return orig_finalize(self, population)

        wrapped_finalize_variables_init._merges_ny_alias_rows = True
        SimulationBuilder.finalize_variables_init = wrapped_finalize_variables_init

    orig_to_input_dict = getattr(CoreSimBuild, "to_input_dict", None)
    if callable(orig_to_input_dict) and not getattr(
        orig_to_input_dict, "_strips_ny_placeholder_inputs", False
    ):

        @wraps(orig_to_input_dict)
        def wrapped_to_input_dict(self, *args, **kwargs):
            res = orig_to_input_dict(self, *args, **kwargs)
            inc_comp = (
                bool(args[0])
                if args
                else bool(kwargs.get("include_computed_variables", False))
            )
            if inc_comp or not isinstance(res, dict):
                return res
            tu_pop = (
                self.populations.get("tax_unit")
                if isinstance(getattr(self, "populations", None), dict)
                else None
            )
            if tu_pop is None:
                return res
            from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                _tax_unit_explicit_input_mask as _exp_export_mask,
            )

            for vname in _NY_TRACKED_TAX_UNIT_VARS:
                v_map = res.get(vname)
                if not isinstance(v_map, dict):
                    continue
                for p_str, vals in list(v_map.items()):
                    try:
                        exp_m = _exp_export_mask(tu_pop, vname, p_str)
                    except Exception:
                        continue
                    if exp_m is None or len(exp_m) != tu_pop.count or exp_m.all():
                        continue
                    if not exp_m.any():
                        v_map.pop(p_str, None)
                        continue
                    try:
                        p_mask = self.map_result(exp_m, "tax_unit", "person")
                    except Exception:
                        continue
                    if isinstance(vals, list) and len(vals) == len(p_mask):
                        v_map[p_str] = [
                            val if bool(m) else None for val, m in zip(vals, p_mask)
                        ]
                if not v_map:
                    res.pop(vname, None)
            return res

        wrapped_to_input_dict._strips_ny_placeholder_inputs = True
        CoreSimBuild.to_input_dict = wrapped_to_input_dict

    orig_to_input_df = getattr(CoreSimBuild, "to_input_dataframe", None)
    if callable(orig_to_input_df) and not getattr(
        orig_to_input_df, "_strips_ny_placeholder_inputs", False
    ):

        @wraps(orig_to_input_df)
        def wrapped_to_input_dataframe(self, *args, **kwargs):
            df = orig_to_input_df(self, *args, **kwargs)
            inc_comp = (
                bool(args[0])
                if args
                else bool(kwargs.get("include_computed_variables", False))
            )
            if inc_comp or df is None or not hasattr(df, "columns"):
                return df
            tu_pop = (
                self.populations.get("tax_unit")
                if isinstance(getattr(self, "populations", None), dict)
                else None
            )
            if tu_pop is None:
                return df
            import pandas as _pd_ex
            from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                _tax_unit_explicit_input_mask as _exp_df_mask,
            )

            drop_cols = []
            for col in list(df.columns):
                if "__" not in col:
                    continue
                vname, p_str = col.split("__", 1)
                if vname not in _NY_TRACKED_TAX_UNIT_VARS:
                    continue
                try:
                    exp_m = _exp_df_mask(tu_pop, vname, p_str)
                except Exception:
                    continue
                if exp_m is None or len(exp_m) != tu_pop.count or exp_m.all():
                    continue
                if not exp_m.any():
                    drop_cols.append(col)
                    continue
                try:
                    p_mask = self.map_result(exp_m, "tax_unit", "person")
                except Exception:
                    continue
                if len(df) == len(p_mask):
                    vals_obj = df[col].astype(object)
                    vals_obj = vals_obj.where(
                        _pd_ex.Series(p_mask, index=df.index), None
                    )
                    df[col] = vals_obj
            if drop_cols:
                df = df.drop(columns=drop_cols)
            return df

        wrapped_to_input_dataframe._strips_ny_placeholder_inputs = True
        CoreSimBuild.to_input_dataframe = wrapped_to_input_dataframe


_install_ltci_multidim_hook()


class CountryTaxBenefitSystem(TaxBenefitSystem):
    """
    The tax-benefit system for the United States.
    This structure is a modification of the -core
    package's base TaxBenefitSystem class.

    Args:
        reform (tuple | None): A tuple of reforms to apply to the system.
        If no reform is applied, the system will be initialized with the
        default tax/benefit parameters.

        start_instant(str: ISO date format YYYY-MM-DD): Optional; The first
        date checked when deciding which structural reforms apply; defaults
        to 2024-01-01. Most structural reforms are checked on January 1 of
        ten consecutive years from this date, and some only on this date, so
        set it when a reform's parameter turns on outside those dates.
    """

    variables_dir = COUNTRY_DIR / "variables"
    _social_security_input_compatibility = True
    _ltss_home_share_sync = True
    _ltss_input_sync = True
    # ``modify_parameters`` below refuses a tree its modifier returns other
    # than the one it was handed or one this system put in place itself
    # (``own_installed_tree``); ``SharedParameterPolicy`` leaves that to it.
    owns_installed_tree = True
    auto_carry_over_input_variables = True
    basic_inputs = [
        "state_name",
        "employment_income",
        "age",
    ]
    modelled_policies = COUNTRY_DIR / "programs.yaml"

    def preprocess_situation(self, situation, default_period=None):
        _PENDING_LTCI_MULTIDIM.set(None)
        import math
        import numpy as np

        situation = put_everyone_in_only_household(situation)
        situation = infer_missing_marital_units(situation, default_period, self)
        people = situation.get("people")
        if isinstance(people, dict):
            from policyengine_core import periods as pe_periods

            def _parse_period(raw_p):
                if raw_p is None:
                    return None
                try:
                    return pe_periods.period(str(raw_p))
                except Exception:
                    return None

            default_period_obj = _parse_period(default_period)
            if default_period_obj is not None and str(default_period_obj) != str(
                default_period
            ):
                from policyengine_core.periods import ETERNITY as _PE_ETERNITY

                canon_dp = str(default_period_obj)
                for ent_plural in (
                    "people",
                    "households",
                    "families",
                    "tax_units",
                    "marital_units",
                    "spm_units",
                ):
                    ent_dict = situation.get(ent_plural)
                    if not isinstance(ent_dict, dict):
                        continue
                    for inst_data in ent_dict.values():
                        if not isinstance(inst_data, dict):
                            continue
                        for k_var, raw_v in list(inst_data.items()):
                            if (
                                k_var == "members"
                                or raw_v is None
                                or isinstance(raw_v, dict)
                            ):
                                continue
                            v_obj = self.variables.get(k_var)
                            if (
                                v_obj is not None
                                and getattr(v_obj, "definition_period", None)
                                != _PE_ETERNITY
                            ):
                                inst_data[k_var] = {canon_dp: raw_v}
            num_key = "medicaid_ltss_home_ownership_share_numerator"
            den_key = "medicaid_ltss_home_ownership_share_denominator"
            ord_key = "medicaid_ltss_home_ownership_share"
            if any(
                isinstance(p_data, dict) and num_key in p_data
                for p_data in people.values()
            ):
                for p_data in people.values():
                    if not isinstance(p_data, dict):
                        continue
                    for k_var in (num_key, den_key, ord_key):
                        raw_d = p_data.get(k_var)
                        if isinstance(raw_d, dict):
                            canon_d = {}
                            needs_canon = False
                            for k, v in raw_d.items():
                                pk = _parse_period(k)
                                ck = str(pk) if pk is not None else str(k)
                                if ck != str(k):
                                    needs_canon = True
                                canon_d[ck] = v
                            if needs_canon:
                                p_data[k_var] = canon_d

            axes_raw = situation.get("axes")
            if isinstance(axes_raw, (list, tuple)):
                norm_axes = []
                for ax_group in axes_raw:
                    if isinstance(ax_group, (list, tuple)):
                        norm_group = []
                        for ax in ax_group:
                            if isinstance(ax, dict):
                                ax_copy = dict(ax)
                                raw_ax_p = ax_copy.get("period")
                                if raw_ax_p is None and default_period is not None:
                                    pk = _parse_period(default_period)
                                    if pk is not None:
                                        ax_copy["period"] = str(pk)
                                elif raw_ax_p is not None:
                                    pk = _parse_period(raw_ax_p)
                                    if pk is not None and str(pk) != str(raw_ax_p):
                                        ax_copy["period"] = str(pk)
                                norm_group.append(ax_copy)
                            else:
                                norm_group.append(ax)
                        norm_axes.append(norm_group)
                    else:
                        norm_axes.append(ax_group)
                situation["axes"] = norm_axes

            normalized_households = _normalize_household_states(
                people,
                situation.get("households"),
                default_period,
                situation.get("axes"),
            )
            if normalized_households is not None:
                situation = {**situation, "households": normalized_households}
            migrated_people, migrated_axes = _enter_inputs_before_response(
                people, situation.get("axes"), default_period, self
            )
            if migrated_people is not None:
                people = migrated_people
                situation = {**situation, "people": migrated_people}
            if migrated_axes is not None:
                situation = {**situation, "axes": migrated_axes}

            def _tag_omitted_sparse_zero_default_inputs(
                var_name, omitted_sentinel=-0.0
            ):
                per_person_periods = {}
                all_periods = set()
                person_keys = list(people.keys())
                for pid, p_data in people.items():
                    if not isinstance(p_data, dict) or var_name not in p_data:
                        per_person_periods[pid] = set()
                        continue
                    raw_val = p_data[var_name]
                    if raw_val is None:
                        per_person_periods[pid] = set()
                        continue
                    if isinstance(raw_val, dict):
                        ps = set()
                        for k, v in list(raw_val.items()):
                            if v is None:
                                continue
                            pk = _parse_period(k)
                            if pk is not None:
                                canon = str(pk)
                                ps.add(canon)
                                if canon != str(k):
                                    raw_val[canon] = raw_val.pop(k)
                        per_person_periods[pid] = ps
                        all_periods.update(ps)
                    elif default_period_obj is not None:
                        canon = str(default_period_obj)
                        per_person_periods[pid] = {canon}
                        all_periods.add(canon)
                    else:
                        per_person_periods[pid] = set()
                axes = situation.get("axes")
                if isinstance(axes, (list, tuple)):
                    for ax_group in axes:
                        if not isinstance(ax_group, (list, tuple)):
                            continue
                        for ax in ax_group:
                            if isinstance(ax, dict) and ax.get("name") == var_name:
                                ax_p = _parse_period(ax.get("period") or default_period)
                                ax_idx = ax.get("index", 0)
                                if (
                                    ax_p is not None
                                    and isinstance(ax_idx, (int, np.integer))
                                    and not isinstance(ax_idx, bool)
                                    and 0 <= int(ax_idx) < len(person_keys)
                                ):
                                    canon = str(ax_p)
                                    all_periods.add(canon)
                                    per_person_periods.setdefault(
                                        person_keys[int(ax_idx)], set()
                                    ).add(canon)
                if not all_periods:
                    return
                for pid, p_data in people.items():
                    if not isinstance(p_data, dict):
                        continue
                    missing = all_periods - per_person_periods.get(pid, set())
                    if not missing:
                        continue
                    raw_val = p_data.get(var_name)
                    if isinstance(raw_val, dict):
                        target_d = raw_val
                    elif raw_val is not None and default_period_obj is not None:
                        target_d = {str(default_period_obj): raw_val}
                    else:
                        target_d = {}
                    for p_str in missing:
                        target_d[p_str] = omitted_sentinel
                    p_data[var_name] = target_d

            def _mark_explicit_sparse_inputs(var_name, marker_name):
                per_person_periods = {}
                all_periods = set()
                person_keys = list(people.keys())
                for pid, p_data in people.items():
                    if not isinstance(p_data, dict) or var_name not in p_data:
                        per_person_periods[pid] = set()
                        continue
                    raw_val = p_data[var_name]
                    if raw_val is None:
                        per_person_periods[pid] = set()
                        continue
                    if isinstance(raw_val, dict):
                        ps = set()
                        for k, v in list(raw_val.items()):
                            if v is None:
                                continue
                            pk = _parse_period(k)
                            if pk is not None:
                                canon = str(pk)
                                ps.add(canon)
                                if canon != str(k):
                                    raw_val[canon] = raw_val.pop(k)
                        per_person_periods[pid] = ps
                        all_periods.update(ps)
                    elif default_period_obj is not None:
                        canon = str(default_period_obj)
                        per_person_periods[pid] = {canon}
                        all_periods.add(canon)
                    else:
                        per_person_periods[pid] = set()
                axes = situation.get("axes")
                if isinstance(axes, (list, tuple)):
                    for ax_group in axes:
                        if not isinstance(ax_group, (list, tuple)):
                            continue
                        for ax in ax_group:
                            if isinstance(ax, dict) and ax.get("name") == var_name:
                                ax_p = _parse_period(ax.get("period") or default_period)
                                ax_idx = ax.get("index", 0)
                                if (
                                    ax_p is not None
                                    and isinstance(ax_idx, (int, np.integer))
                                    and not isinstance(ax_idx, bool)
                                    and 0 <= int(ax_idx) < len(person_keys)
                                ):
                                    canon = str(ax_p)
                                    all_periods.add(canon)
                                    per_person_periods.setdefault(
                                        person_keys[int(ax_idx)], set()
                                    ).add(canon)
                if not all_periods:
                    return
                for pid, p_data in people.items():
                    if not isinstance(p_data, dict) or marker_name in p_data:
                        continue
                    supplied = per_person_periods.get(pid, set())
                    p_data[marker_name] = {
                        p_str: (1 if p_str in supplied else 0) for p_str in all_periods
                    }

            _mark_explicit_sparse_inputs(
                "medicaid_ltss_home_ownership_share",
                "medicaid_ltss_home_ownership_share_explicit_marker",
            )
            _mark_explicit_sparse_inputs(
                "medicaid_ltss_home_ownership_share_numerator",
                "medicaid_ltss_home_ownership_share_numerator_explicit_marker",
            )
            _mark_explicit_sparse_inputs(
                "medicaid_ltss_home_ownership_share_denominator",
                "medicaid_ltss_home_ownership_share_denominator_explicit_marker",
            )
            for ssi_key in ("ssi_earned_income", "ssi_unearned_income"):
                _tag_omitted_sparse_zero_default_inputs(ssi_key, omitted_sentinel=-0.0)

            init_key = "medicaid_ltss_is_initial_eligibility_determination"
            marker_key = "nm_medicaid_ltss_explicit_initial_determination"
            axes = situation.get("axes")
            swept_init_targets = []
            swept_precision_targets = {k: set() for k, _ in _LTSS_PRECISION_PAIRS}
            swept_explicit_targets = {k: set() for k, _ in _LTSS_EXPLICIT_MARKER_PAIRS}
            if isinstance(axes, (list, tuple)):
                person_keys = list(people.keys())
                for dim in axes:
                    if not isinstance(dim, (list, tuple)):
                        continue
                    for ax in dim:
                        if not isinstance(ax, dict):
                            continue
                        ax_name = ax.get("name")
                        ax_idx = ax.get("index", 0)
                        ax_p = ax.get("period") or default_period
                        if (
                            ax_p is not None
                            and isinstance(ax_idx, (int, np.integer))
                            and not isinstance(ax_idx, bool)
                            and 0 <= int(ax_idx) < len(person_keys)
                        ):
                            target = (person_keys[int(ax_idx)], str(ax_p))
                            if ax_name == init_key:
                                swept_init_targets.append(target)
                            if ax_name in swept_precision_targets:
                                swept_precision_targets[ax_name].add(target)
                            if ax_name in swept_explicit_targets:
                                swept_explicit_targets[ax_name].add(target)
            if swept_init_targets or any(
                isinstance(p_data, dict) and init_key in p_data
                for p_data in people.values()
            ):
                for p_data in people.values():
                    if not isinstance(p_data, dict) or init_key not in p_data:
                        continue
                    if marker_key in p_data:
                        continue
                    raw_init = p_data.get(init_key)
                    if isinstance(raw_init, dict):
                        marker_dict = {}
                        for p_str, val in raw_init.items():
                            if val is None:
                                continue
                            marker_dict[str(p_str)] = 1 if bool(val) else -1
                        if marker_dict:
                            p_data[marker_key] = marker_dict
                    elif raw_init is not None and default_period is not None:
                        p_data[marker_key] = {
                            str(default_period): 1 if bool(raw_init) else -1
                        }
                for pid, ax_p_str in swept_init_targets:
                    p_data = people.get(pid)
                    if not isinstance(p_data, dict):
                        continue
                    existing = p_data.get(marker_key)
                    if isinstance(existing, dict):
                        existing.setdefault(ax_p_str, 1)
                    elif existing is None:
                        p_data[marker_key] = {ax_p_str: 1}
            for base_key, m_key in _LTSS_EXPLICIT_MARKER_PAIRS:
                swept_m = swept_explicit_targets[base_key]
                if not swept_m and not any(
                    isinstance(p_data, dict) and base_key in p_data
                    for p_data in people.values()
                ):
                    continue
                for pid, p_data in people.items():
                    if (
                        not isinstance(p_data, dict)
                        or base_key not in p_data
                        or m_key in p_data
                    ):
                        continue
                    raw_val = p_data.get(base_key)
                    if isinstance(raw_val, dict):
                        m_dict = {
                            str(p_str): True
                            for p_str, v in raw_val.items()
                            if v is not None
                        }
                        if m_dict:
                            p_data[m_key] = m_dict
                    elif raw_val is not None and default_period is not None:
                        p_data[m_key] = {str(default_period): True}
                for pid, ax_p_str in swept_m:
                    p_data = people.get(pid)
                    if not isinstance(p_data, dict):
                        continue
                    existing_m = p_data.get(m_key)
                    if isinstance(existing_m, dict):
                        existing_m.setdefault(ax_p_str, True)
                    elif existing_m is None:
                        p_data[m_key] = {ax_p_str: True}
            for base_key, res_key in _LTSS_PRECISION_PAIRS:
                if not any(
                    isinstance(p_data, dict) and base_key in p_data
                    for p_data in people.values()
                ):
                    continue
                swept_set = swept_precision_targets[base_key]
                force_write = (
                    (base_key in _LTSS_DERIVED_PRECISION_KEYS)
                    or (
                        base_key
                        in (
                            "medicaid_ltss_home_market_value",
                            "medicaid_ltss_home_encumbrances",
                        )
                    )
                    or bool(swept_set)
                )
                for pid, p_data in people.items():
                    if (
                        not isinstance(p_data, dict)
                        or base_key not in p_data
                        or res_key in p_data
                    ):
                        continue
                    raw_val = p_data.get(base_key)
                    if isinstance(raw_val, dict):
                        res_dict = {}
                        any_nonzero = False
                        for p_str, v in raw_val.items():
                            if (
                                v is None
                                or isinstance(v, bool)
                                or (pid, str(p_str)) in swept_set
                            ):
                                continue
                            try:
                                if isinstance(v, str):
                                    from policyengine_core.tools import eval_expression

                                    fv = float(eval_expression(v))
                                else:
                                    fv = float(v)
                            except Exception:
                                continue
                            if not math.isfinite(fv):
                                continue
                            lo = float(np.float32(fv - float(np.float32(fv))))
                            res_dict[str(p_str)] = lo
                            if lo != 0.0:
                                any_nonzero = True
                        if res_dict and (any_nonzero or force_write):
                            p_data[res_key] = res_dict
                    elif (
                        raw_val is not None
                        and not isinstance(raw_val, bool)
                        and default_period is not None
                        and (pid, str(default_period)) not in swept_set
                    ):
                        try:
                            if isinstance(raw_val, str):
                                from policyengine_core.tools import eval_expression

                                fv = float(eval_expression(raw_val))
                            else:
                                fv = float(raw_val)
                        except Exception:
                            fv = float("nan")
                        if math.isfinite(fv):
                            lo = float(np.float32(fv - float(np.float32(fv))))
                            if lo != 0.0 or force_write:
                                p_data[res_key] = {str(default_period): lo}
        people = situation.get("people")
        if isinstance(people, dict):
            import numpy as np
            from policyengine_core import periods as pe_periods

            sparse_marker_pairs = (
                ("medicaid_ltss_csra", "medicaid_ltss_csra_explicit_input_marker"),
                (
                    "ar_medicaid_ltss_is_month_of_institutional_entry",
                    "ar_medicaid_ltss_entry_month_explicit_marker",
                ),
                (
                    "ok_medicaid_ltss_is_month_of_separation_from_parents",
                    "ok_medicaid_ltss_minor_separation_explicit_marker",
                ),
                (
                    "ky_medicaid_ltss_is_month_of_separation_from_parents",
                    "ky_medicaid_ltss_minor_separation_explicit_marker",
                ),
                (
                    "ky_medicaid_ltss_is_month_of_institutional_separation",
                    "ky_medicaid_ltss_institutional_separation_explicit_marker",
                ),
                (
                    "ky_medicaid_ltss_receives_magi_medicaid",
                    "ky_medicaid_ltss_receives_magi_medicaid_explicit_marker",
                ),
                (
                    "medicaid_ltss_long_term_care_insurance_income",
                    "medicaid_ltss_ltci_explicit_input_marker",
                ),
                (
                    "medicaid_ltss_is_initial_eligibility_determination",
                    "medicaid_ltss_initial_determination_explicit_marker",
                ),
            )
            axes = situation.get("axes")
            axes_list = None
            axes_changed = False
            if isinstance(axes, (list, tuple)):
                axes_list = [
                    [dict(ax) if isinstance(ax, dict) else ax for ax in dim]
                    if isinstance(dim, (list, tuple))
                    else dim
                    for dim in axes
                ]
            person_keys = list(people.keys())
            # Isolate per-person annual vs monthly LTCI inputs so another
            # household's monthly input never alters an applicant's annual
            # division (set_input_divide_by_period) or shadows an annual input
            # under a formula-free set_input=None reform.
            ltci_key = "medicaid_ltss_long_term_care_insurance_income"
            ltci_var = self.variables.get(ltci_key)
            ltci_set_input = getattr(ltci_var, "set_input", None)
            ltci_set_input_name = getattr(ltci_set_input, "__name__", "")

            def _ltci_period_months(p_obj_in):
                if p_obj_in.unit == "month" and p_obj_in.size >= 1:
                    fm = p_obj_in.first_month
                    return [fm.offset(i, "month") for i in range(p_obj_in.size)]
                if p_obj_in.unit == "year" and p_obj_in.size >= 1:
                    fm = p_obj_in.first_month
                    return [fm.offset(i, "month") for i in range(12 * p_obj_in.size)]
                return []

            def _ltci_canon_period(raw_p_in):
                # Core's SimulationBuilder round-trips period keys through str(),
                # which normalizes e.g. "month:2026-01:12" to "2026" (unit="year")
                # while keeping "month:2026-06:2" as unit="month".
                return pe_periods.period(str(pe_periods.period(str(raw_p_in))))

            def _ltci_is_divided(p_obj_in):
                # Core invokes set_input_divide_by_period to split a multi-month
                # period into monthly subperiods only when the variable's
                # definition_period is MONTH and the input period unit differs
                # (e.g. YEAR -> 12 months). For an annual-flow reform
                # (definition_period == YEAR), sub-year periods like
                # month:2026-01:2 map to a single annual period and must NOT
                # be rewritten into separate monthly keys.
                ltci_def_unit = getattr(ltci_var, "definition_period", "month")
                return (
                    ltci_set_input_name == "set_input_divide_by_period"
                    and ltci_def_unit == "month"
                    and p_obj_in.unit != "month"
                    and len(_ltci_period_months(p_obj_in)) > 1
                )

            # Unconditionally canonicalize LTCI axis period strings (e.g.
            # "year:2026:1" -> "2026") and reject out-of-range person indices
            # (even when count=1, where NumPy would otherwise silently accept an
            # empty slice and corrupt monthly carry/division).
            n_people_ltci = len(people)
            if axes_list is not None:
                for dim in axes_list:
                    if not isinstance(dim, list):
                        continue
                    for ax in dim:
                        if isinstance(ax, dict) and ax.get("name") == ltci_key:
                            ax_i_chk = ax.get("index", 0)
                            if isinstance(ax_i_chk, bool):
                                raise ValueError(
                                    f"Axis index {ax_i_chk!r} must be an integer, not bool, on {ltci_key}"
                                )
                            if isinstance(ax_i_chk, (int, np.integer)) and not (
                                0 <= int(ax_i_chk) < n_people_ltci
                            ):
                                raise ValueError(
                                    f"Axis index {ax_i_chk} out of range for {n_people_ltci} people on {ltci_key}"
                                )
                            raw_ax_p = ax.get("period")
                            if raw_ax_p is not None:
                                try:
                                    canon_ax_p = str(_ltci_canon_period(raw_ax_p))
                                    if str(raw_ax_p) != canon_ax_p:
                                        ax["period"] = canon_ax_p
                                        axes_changed = True
                                except Exception:
                                    pass

            ltci_month_periods = set()
            ltci_divided_periods = set()
            ltci_nondiv_multi_periods = set()

            for pid, p_data in people.items():
                if not isinstance(p_data, dict) or ltci_key not in p_data:
                    continue
                raw_v = p_data[ltci_key]
                raw_keys = (
                    list(raw_v.keys())
                    if isinstance(raw_v, dict)
                    else (
                        [str(default_period)]
                        if raw_v is not None and default_period is not None
                        else []
                    )
                )
                for raw_p in raw_keys:
                    if isinstance(raw_v, dict) and raw_v[raw_p] is None:
                        continue
                    try:
                        p_obj = _ltci_canon_period(raw_p)
                        ms_p = _ltci_period_months(p_obj)
                        if len(ms_p) == 1:
                            ltci_month_periods.add(ms_p[0])
                        elif len(ms_p) > 1:
                            if _ltci_is_divided(p_obj):
                                ltci_divided_periods.add(p_obj)
                            else:
                                ltci_nondiv_multi_periods.add(p_obj)
                    except Exception:
                        pass
            if axes_list is not None:
                for dim in axes_list:
                    if not isinstance(dim, list):
                        continue
                    for ax in dim:
                        if (
                            isinstance(ax, dict)
                            and ax.get("name") == ltci_key
                            and _is_valid_ltci_axis(ax, n_people_ltci)
                        ):
                            ax_p = ax.get("period") or default_period
                            if ax_p is not None:
                                try:
                                    p_obj = _ltci_canon_period(ax_p)
                                    ms_p = _ltci_period_months(p_obj)
                                    if len(ms_p) == 1:
                                        ltci_month_periods.add(ms_p[0])
                                    elif len(ms_p) > 1:
                                        if _ltci_is_divided(p_obj):
                                            ltci_divided_periods.add(p_obj)
                                        else:
                                            ltci_nondiv_multi_periods.add(p_obj)
                                except Exception:
                                    pass

            # Transitive closure of divided (year-unit) LTCI periods
            # intersecting any 1-month LTCI input/axis or another distinct
            # divided period. Same-unit multi-month inputs (e.g.
            # month:2026-06:2) and set_input=None multi-month inputs are
            # never divided — they are preserved intact and synthesized via
            # exact Core carry/uprating for any target 1-month period written
            # by another applicant.
            affected_divided = set()
            if ltci_divided_periods and (
                ltci_month_periods
                or len(ltci_divided_periods) >= 2
                or (n_people_ltci >= 2 and ltci_nondiv_multi_periods)
            ):
                div_months_map = {
                    mp: set(_ltci_period_months(mp)) for mp in ltci_divided_periods
                }
                affected_months = set(ltci_month_periods)
                div_list = list(ltci_divided_periods)
                # When multiple applicants supply divided LTCI inputs in
                # different periods (e.g. A in 2025, B in 2026), Core's zero
                # padding on B's later year overwrites A's carry/uprating
                # unless both divided periods are isolated into monthly rows.
                if n_people_ltci >= 2 and (
                    len(ltci_divided_periods) >= 2 or ltci_nondiv_multi_periods
                ):
                    for mp_div in ltci_divided_periods:
                        affected_divided.add(mp_div)
                        affected_months.update(div_months_map[mp_div])
                for idx_i, mp_i in enumerate(div_list):
                    ms_i = div_months_map[mp_i]
                    for mp_j in div_list[idx_i + 1 :]:
                        if ms_i & div_months_map[mp_j]:
                            affected_divided.add(mp_i)
                            affected_divided.add(mp_j)
                            affected_months.update(ms_i)
                            affected_months.update(div_months_map[mp_j])
                changed_aff = True
                while changed_aff:
                    changed_aff = False
                    for mp_div in ltci_divided_periods:
                        if mp_div in affected_divided:
                            continue
                        ms_m = div_months_map[mp_div]
                        if ms_m & affected_months:
                            affected_divided.add(mp_div)
                            affected_months.update(ms_m)
                            changed_aff = True

            ltci_sentinel_periods = set()
            ltci_carry_synthetic_pairs = set()
            need_ltci_isolation = (
                ltci_set_input_name == "set_input_divide_by_period"
                or ltci_set_input is None
            ) and (
                bool(affected_divided)
                or (
                    bool(ltci_month_periods)
                    and (bool(ltci_divided_periods) or bool(ltci_nondiv_multi_periods))
                )
                or (bool(ltci_nondiv_multi_periods) and len(people) > 1)
            )
            if need_ltci_isolation:
                from policyengine_core import tools as _pe_tools

                def _ltci_eval_float(raw_num):
                    if isinstance(raw_num, str):
                        raw_num = _pe_tools.eval_expression(raw_num)
                    return float(raw_num)

                ltci_v = self.variables.get(ltci_key)
                ltci_has_adds_subs = ltci_v is not None and bool(
                    getattr(ltci_v, "adds", None) or getattr(ltci_v, "subtracts", None)
                )
                ltci_can_uprate = (
                    ltci_v is not None
                    and getattr(ltci_v, "uprating", None) is not None
                    and not ltci_has_adds_subs
                )
                ltci_can_carry = (
                    bool(getattr(self, "auto_carry_over_input_variables", True))
                    and ltci_v is not None
                    and getattr(ltci_v, "calculate_output", None) is None
                    and not ltci_has_adds_subs
                )

                # Collect valid LTCI axes per person across dimensions.
                # Invalid / out-of-range axes are left untouched for Core to reject.
                person_1mo_axes = {}
                person_divided_axes = {}
                person_divided_axis_order = {}
                person_unaff_div_axes = {}
                person_nondiv_axes = {}
                axis_entries_by_dim = {}
                if axes_list is not None:
                    for dim_i, dim in enumerate(axes_list):
                        if not isinstance(dim, list):
                            continue
                        for ax_pos, ax in enumerate(dim):
                            if not (
                                isinstance(ax, dict)
                                and ax.get("name") == ltci_key
                                and _is_valid_ltci_axis(ax, n_people_ltci)
                            ):
                                continue
                            ax_p_r = ax.get("period") or default_period
                            try:
                                ax_p_o = _ltci_canon_period(ax_p_r)
                            except Exception:
                                continue
                            ax_i = int(ax.get("index", 0))
                            ms_a = _ltci_period_months(ax_p_o)
                            ax_mn = float(ax["min"])
                            ax_mx = float(ax["max"])
                            ax_cnt = int(ax["count"])
                            if len(ms_a) == 1:
                                person_1mo_axes.setdefault(ax_i, {})[ms_a[0]] = (
                                    dim_i,
                                    ax_mn,
                                    ax_mx,
                                    ax_cnt,
                                )
                            elif _ltci_is_divided(ax_p_o):
                                span_a = tuple(ms_a)
                                if ax_p_o in affected_divided:
                                    # Preserve first insertion position on repeated
                                    # axes (matches Core's dict key ordering).
                                    person_divided_axis_order.setdefault(
                                        ax_i, {}
                                    ).setdefault(span_a, (dim_i, ax_pos))
                                    person_divided_axes.setdefault(ax_i, {})[span_a] = (
                                        ax_p_o,
                                        dim_i,
                                        ax_pos,
                                        ax,
                                    )
                                    axis_entries_by_dim.setdefault(dim_i, set()).add(
                                        ax_pos
                                    )
                                else:
                                    person_unaff_div_axes.setdefault(ax_i, {})[
                                        span_a
                                    ] = (
                                        ax_p_o,
                                        dim_i,
                                        ax_pos,
                                        ax_mn,
                                        ax_mx,
                                        ax_cnt,
                                    )
                            elif len(ms_a) > 1:
                                person_nondiv_axes.setdefault(ax_i, {})[ax_p_o] = (
                                    dim_i,
                                    ax_mn,
                                    ax_mx,
                                    ax_cnt,
                                )

                pending_multidim = []
                used_sentinel_months = {str(p_m) for p_m in ltci_month_periods}
                rewritten_months = set()
                person_cand_by_period = {}

                def _alloc_sentinel():
                    for s_yr in range(1800, 1850):
                        for s_mo in range(1, 13):
                            cand = f"{s_yr:04d}-{s_mo:02d}"
                            if cand not in used_sentinel_months:
                                used_sentinel_months.add(cand)
                                ltci_sentinel_periods.add(cand)
                                return cand
                    return "1899-12"

                for p_idx, (pid, p_data) in enumerate(people.items()):
                    if not isinstance(p_data, dict):
                        person_cand_by_period[p_idx] = {}
                        continue
                    has_static = ltci_key in p_data
                    out_d = {}
                    if has_static:
                        raw_v = p_data[ltci_key]
                        if isinstance(raw_v, dict):
                            out_d = dict(raw_v)
                        elif raw_v is not None and default_period is not None:
                            out_d = {str(default_period): raw_v}
                    p_1mo_ax = person_1mo_axes.get(p_idx, {})
                    p_div_ax = person_divided_axes.get(p_idx, {})
                    p_div_ax_ord = person_divided_axis_order.get(p_idx, {})
                    p_unaff_ax = person_unaff_div_axes.get(p_idx, {})
                    p_nondiv_ax = person_nondiv_axes.get(p_idx, {})

                    static_1mo = {}
                    static_div = {}
                    static_div_keys = {}
                    static_div_order = {}
                    unaff_static_div = {}
                    unaff_static_div_order = {}
                    static_nondiv_multi = {}
                    for order_pos, (k_orig, v_orig) in enumerate(list(out_d.items())):
                        if v_orig is None:
                            continue
                        try:
                            po_orig = _ltci_canon_period(k_orig)
                        except Exception:
                            continue
                        ms_o = _ltci_period_months(po_orig)
                        try:
                            val_f = _ltci_eval_float(v_orig)
                        except Exception:
                            continue
                        if len(ms_o) == 1:
                            static_1mo[ms_o[0]] = (k_orig, val_f)
                        elif _ltci_is_divided(po_orig):
                            span_o = tuple(ms_o)
                            if po_orig in affected_divided:
                                static_div[span_o] = (po_orig, k_orig, val_f)
                                static_div_keys.setdefault(span_o, []).append(k_orig)
                                static_div_order.setdefault(span_o, order_pos)
                            else:
                                unaff_static_div[span_o] = (po_orig, ms_o, val_f)
                                unaff_static_div_order.setdefault(span_o, order_pos)
                        elif len(ms_o) > 1:
                            static_nondiv_multi[po_orig] = val_f

                    covered_months = set(static_1mo.keys()) | set(p_1mo_ax.keys())
                    dynamic_months = set(p_1mo_ax.keys())
                    static_month_vals = {
                        mp_k: val_k
                        for mp_k, (_, val_k) in static_1mo.items()
                        if mp_k not in p_1mo_ax
                    }

                    # Per-person isolated input candidate pool for exact Core
                    # carry/uprating synthesis.
                    cands = {}
                    for mp_k, (_, val_k) in static_1mo.items():
                        cands[mp_k] = ("static", val_k)
                    for mp_k, ax_spec_1 in p_1mo_ax.items():
                        cands[mp_k] = ("axis_1mo", ax_spec_1)
                    for po_s, val_s in static_nondiv_multi.items():
                        cands[po_s] = ("static", val_s)
                    for po_a, ax_spec_nd in p_nondiv_ax.items():
                        cands[po_a] = ("axis_raw", ax_spec_nd)

                    # Track unaffected earlier/other divided inputs (both static
                    # and axis, e.g. 2025 annual sweep $12k-$24k) as read-only
                    # carry/uprating sources in shortest-first order.
                    if unaff_static_div or p_unaff_ax:
                        u_queue = []
                        for span_ua, (
                            po_ua,
                            dim_ua,
                            pos_ua,
                            mn_ua,
                            mx_ua,
                            cnt_ua,
                        ) in p_unaff_ax.items():
                            ord_ua = (
                                unaff_static_div_order[span_ua]
                                if span_ua in unaff_static_div_order
                                else (100000 + dim_ua * 1000 + pos_ua)
                            )
                            u_queue.append(
                                (
                                    len(span_ua),
                                    ord_ua,
                                    "axis",
                                    list(span_ua),
                                    (dim_ua, mn_ua, mx_ua, cnt_ua),
                                )
                            )
                        for span_us, (
                            _po_us,
                            ms_us,
                            val_us,
                        ) in unaff_static_div.items():
                            if span_us in p_unaff_ax:
                                continue
                            u_queue.append(
                                (
                                    len(span_us),
                                    unaff_static_div_order[span_us],
                                    "static",
                                    ms_us,
                                    val_us,
                                )
                            )
                        u_queue.sort(key=lambda item: (item[0], item[1]))
                        for _un, _uo, u_kind, u_ms, u_pay in u_queue:
                            u_cov = [m for m in u_ms if m in covered_months]
                            u_rem = [m for m in u_ms if m not in covered_months]
                            if not u_rem:
                                continue
                            covered_months.update(u_rem)
                            if u_kind == "static":
                                if axes_list and any(
                                    m in dynamic_months for m in u_cov
                                ):
                                    dynamic_months.update(u_rem)
                                    for um in u_rem:
                                        cands[um] = (
                                            "axis_div",
                                            (
                                                0,
                                                float(u_pay),
                                                float(u_pay),
                                                1,
                                                u_cov,
                                                len(u_rem),
                                            ),
                                        )
                                else:
                                    u_cov_sum = sum(
                                        static_month_vals.get(m, 0.0) for m in u_cov
                                    )
                                    u_per_mo = (float(u_pay) - u_cov_sum) / float(
                                        len(u_rem)
                                    )
                                    for um in u_rem:
                                        static_month_vals[um] = u_per_mo
                                        cands[um] = ("static", u_per_mo)
                            else:
                                dim_ua, mn_ua, mx_ua, cnt_ua = u_pay
                                dynamic_months.update(u_rem)
                                for um in u_rem:
                                    cands[um] = (
                                        "axis_div",
                                        (
                                            dim_ua,
                                            mn_ua,
                                            mx_ua,
                                            cnt_ua,
                                            u_cov,
                                            len(u_rem),
                                        ),
                                    )

                    modified = False
                    if static_div or p_div_ax:
                        queue = []
                        for span_a, (po_a, dim_i, ax_pos_a, ax_obj) in p_div_ax.items():
                            if span_a in static_div:
                                for rk in static_div_keys.get(span_a, ()):
                                    out_d.pop(rk, None)
                                modified = True
                            ms_a = list(span_a)
                            first_dim_a, first_pos_a = p_div_ax_ord.get(
                                span_a, (dim_i, ax_pos_a)
                            )
                            ord_a = (
                                static_div_order[span_a]
                                if span_a in static_div_order
                                else (100000 + first_dim_a * 1000 + first_pos_a)
                            )
                            queue.append(
                                (
                                    len(ms_a),
                                    ord_a,
                                    "axis",
                                    po_a,
                                    ms_a,
                                    dim_i,
                                    (ax_pos_a, ax_obj),
                                )
                            )
                        for span_s, (po_s, k_s, val_s) in static_div.items():
                            if span_s in p_div_ax:
                                continue
                            ms_s = list(span_s)
                            queue.append(
                                (
                                    len(ms_s),
                                    static_div_order[span_s],
                                    "static",
                                    po_s,
                                    ms_s,
                                    None,
                                    (span_s, k_s, val_s),
                                )
                            )
                        queue.sort(key=lambda item: (item[0], item[1]))

                        for _n, _ord, kind, po_e, ms_e, dim_e, payload in queue:
                            cov_for_e = [m for m in ms_e if m in covered_months]
                            rem_for_e = [m for m in ms_e if m not in covered_months]
                            covered_months.update(rem_for_e)
                            if kind == "static":
                                span_s, k_s, val_s = payload
                                needs_dynamic = bool(
                                    axes_list
                                    and any(m in dynamic_months for m in cov_for_e)
                                )
                                if not rem_for_e:
                                    # Check consistency against covered months
                                    # without leaking cross-person zeros.
                                    for rk in static_div_keys.get(span_s, (k_s,)):
                                        out_d.pop(rk, None)
                                    modified = True
                                    if needs_dynamic:
                                        pending_multidim.append(
                                            (
                                                "check_consistent",
                                                p_idx,
                                                po_e,
                                                ("static", float(val_s)),
                                                cov_for_e,
                                            )
                                        )
                                    else:
                                        cov_sum = sum(
                                            static_month_vals.get(m, 0.0)
                                            for m in cov_for_e
                                        )
                                        if abs(float(val_s) - cov_sum) > 1e-3:
                                            raise ValueError(
                                                f"Inconsistent input: variable {ltci_key} has already been set for all months contained in period {po_e}, and value {val_s} provided for {po_e} doesn't match the total ({cov_sum})."
                                            )
                                    continue
                                for rk in static_div_keys.get(span_s, (k_s,)):
                                    out_d.pop(rk, None)
                                modified = True
                                for rm in rem_for_e:
                                    rewritten_months.add(rm)
                                if needs_dynamic:
                                    dynamic_months.update(rem_for_e)
                                    pending_multidim.append(
                                        (
                                            p_idx,
                                            po_e,
                                            ("static", float(val_s)),
                                            cov_for_e,
                                            rem_for_e,
                                        )
                                    )
                                    for rm in rem_for_e:
                                        cands[rm] = ("buffer_month", rm)
                                else:
                                    cov_sum = sum(
                                        static_month_vals.get(m, 0.0) for m in cov_for_e
                                    )
                                    per_mo = (float(val_s) - cov_sum) / float(
                                        len(rem_for_e)
                                    )
                                    for rm in rem_for_e:
                                        out_d[str(rm)] = per_mo
                                        static_month_vals[rm] = per_mo
                                        cands[rm] = ("static", per_mo)
                            else:
                                ax_pos_e, ax_obj_e = payload
                                if not rem_for_e:
                                    # Verify fully-covered axis consistency post-grid
                                    # without leaking cross-person zeros into Core.
                                    pending_multidim.append(
                                        (
                                            "check_consistent",
                                            p_idx,
                                            po_e,
                                            (
                                                "axis",
                                                dim_e,
                                                float(ax_obj_e["min"]),
                                                float(ax_obj_e["max"]),
                                                int(ax_obj_e["count"]),
                                            ),
                                            cov_for_e,
                                        )
                                    )
                                    continue
                                for rm in rem_for_e:
                                    rewritten_months.add(rm)
                                dynamic_months.update(rem_for_e)
                                pending_multidim.append(
                                    (
                                        p_idx,
                                        po_e,
                                        (
                                            "axis",
                                            dim_e,
                                            float(ax_obj_e["min"]),
                                            float(ax_obj_e["max"]),
                                            int(ax_obj_e["count"]),
                                        ),
                                        cov_for_e,
                                        rem_for_e,
                                    )
                                )
                                for rm in rem_for_e:
                                    cands[rm] = ("buffer_month", rm)

                    if modified:
                        p_data[ltci_key] = out_d
                    person_cand_by_period[p_idx] = cands

                # Unified exact Core carry/uprating synthesis for every 1-month
                # period that will exist in the LTCI holder (explicit 1-month
                # inputs/axes OR rewritten divided months), matching Core's
                # Simulation._calculate precedence, uprating factor, carry flag,
                # and active-formula precedence.
                ltci_def_unit = getattr(ltci_v, "definition_period", "month")
                all_target_1mo = (
                    set(ltci_month_periods) | set(rewritten_months)
                    if ltci_def_unit == "month"
                    else set()
                )
                if (
                    ltci_def_unit == "month"
                    and n_people_ltci >= 2
                    and ltci_nondiv_multi_periods
                ):
                    for pm_nd in ltci_nondiv_multi_periods:
                        if pm_nd.unit == "month" and pm_nd.size > 1:
                            all_target_1mo.update(_ltci_period_months(pm_nd))
                # If a variable uprates and any person supplies a month-unit
                # input (single-month or multi-month span), Core's monthly
                # uprating would outrank another person's newer raw non-month
                # (e.g. annual) input unless that non-month input's months are
                # also materialized for per-person carry isolation.
                if (
                    ltci_def_unit == "month"
                    and n_people_ltci >= 2
                    and ltci_can_uprate
                    and all_target_1mo
                ):
                    earliest_1mo_start = min(m_it.start for m_it in all_target_1mo)
                    for p_cands_i in person_cand_by_period.values():
                        for cp_i in p_cands_i:
                            if cp_i.unit != "month" and cp_i.stop >= earliest_1mo_start:
                                all_target_1mo.update(_ltci_period_months(cp_i))
                if (
                    ltci_def_unit == "month"
                    and all_target_1mo
                    and (ltci_can_uprate or ltci_can_carry)
                ):
                    synth_targets = sorted(
                        (tm for tm in all_target_1mo if ltci_v.get_formula(tm) is None),
                        key=lambda m_it: m_it.start,
                    )
                    for p_idx, (pid, p_data) in enumerate(people.items()):
                        if not isinstance(p_data, dict):
                            continue
                        cands_map = person_cand_by_period.get(p_idx, {})
                        if not cands_map:
                            continue
                        own_1mo = {
                            cp
                            for cp in cands_map
                            if cp.unit == "month" and cp.size == 1
                        }
                        cands_items = list(cands_map.items())
                        p_dict = None
                        for tm in synth_targets:
                            if tm in own_1mo:
                                continue
                            win_p = None
                            win_src = None
                            factor = 1.0
                            if ltci_can_uprate:
                                earlier_same_unit = [
                                    (cp, csrc)
                                    for cp, csrc in cands_items
                                    if cp.unit == "month" and cp.start < tm.start
                                ]
                                if earlier_same_unit:
                                    win_p, win_src = max(
                                        earlier_same_unit,
                                        key=lambda it: _core_latest_input_key(
                                            it[0], "month"
                                        ),
                                    )
                                    factor = _core_uprating_factor(
                                        self.parameters,
                                        ltci_v.uprating,
                                        win_p.start,
                                        tm.start,
                                        user=f"Variable {ltci_v.name}",
                                    )
                            if win_p is None and ltci_can_carry:
                                carry_cands = [
                                    (cp, csrc)
                                    for cp, csrc in cands_items
                                    if cp.start <= tm.start
                                ]
                                if carry_cands:
                                    win_p, win_src = max(
                                        carry_cands,
                                        key=lambda it: _core_latest_input_key(
                                            it[0], "month"
                                        ),
                                    )
                                    factor = 1.0
                            if win_p is None:
                                continue
                            tm_s = str(tm)
                            if win_src[0] == "static":
                                if p_dict is None:
                                    cur_v = p_data.get(ltci_key)
                                    if isinstance(cur_v, dict):
                                        p_dict = dict(cur_v)
                                    elif (
                                        cur_v is not None and default_period is not None
                                    ):
                                        p_dict = {str(default_period): cur_v}
                                    else:
                                        p_dict = {}
                                p_dict[tm_s] = float(win_src[1]) * float(factor)
                                ltci_carry_synthetic_pairs.add((pid, tm_s))
                            elif axes_list:
                                pending_multidim.append(
                                    ("synth_carry", p_idx, win_src, tm, factor)
                                )
                                ltci_carry_synthetic_pairs.add((pid, tm_s))
                        if p_dict is not None:
                            p_data[ltci_key] = p_dict

                if axes_list is not None and any(axis_entries_by_dim.values()):
                    new_axes = []
                    old_dim_to_new_dim = {}
                    for dim_i, dim in enumerate(axes_list):
                        if not isinstance(dim, list):
                            old_dim_to_new_dim[dim_i] = len(new_axes)
                            new_axes.append(dim)
                            continue
                        drop_positions = axis_entries_by_dim.get(dim_i, set())
                        if not drop_positions:
                            old_dim_to_new_dim[dim_i] = len(new_axes)
                            new_axes.append(dim)
                            continue
                        new_dim = []
                        dropped_axes = []
                        for ax_pos, ax in enumerate(dim):
                            if ax_pos not in drop_positions:
                                new_dim.append(ax)
                            else:
                                dropped_axes.append(ax)
                        if not new_dim and dropped_axes:
                            ref_ax = dropped_axes[0]
                            dim_cnt = int(ref_ax.get("count", 1))
                            has_pending_for_dim = any(
                                (
                                    e[0]
                                    not in (
                                        "cleanup_sentinel",
                                        "synth_carry",
                                        "check_consistent",
                                    )
                                    and e[2][0] == "axis"
                                    and e[2][1] == dim_i
                                )
                                or (
                                    e[0] == "check_consistent"
                                    and e[3][0] == "axis"
                                    and e[3][1] == dim_i
                                )
                                or (
                                    e[0] == "synth_carry"
                                    and e[2][0] in ("axis_1mo", "axis_raw", "axis_div")
                                    and e[2][1][0] == dim_i
                                )
                                for e in pending_multidim
                            )
                            if dim_cnt > 1 or has_pending_for_dim:
                                sentinel_str = _alloc_sentinel()
                                const_ax = dict(ref_ax)
                                const_ax["period"] = sentinel_str
                                const_ax["min"] = 0.0
                                const_ax["max"] = 0.0
                                new_dim.append(const_ax)
                                pending_multidim.append(
                                    ("cleanup_sentinel", sentinel_str)
                                )
                            else:
                                axes_changed = True
                                continue
                        old_dim_to_new_dim[dim_i] = len(new_axes)
                        new_axes.append(new_dim)
                        axes_changed = True
                    if pending_multidim:
                        remapped_pending = []
                        for entry in pending_multidim:
                            if entry[0] == "cleanup_sentinel":
                                remapped_pending.append(entry)
                            elif entry[0] == "check_consistent":
                                _, p_idx_e, po_e, spec_e, cov_e = entry
                                if spec_e[0] == "axis":
                                    _, old_d, ax_mn, ax_mx, ax_c = spec_e
                                    new_d = old_dim_to_new_dim.get(old_d, old_d)
                                    spec_e = ("axis", new_d, ax_mn, ax_mx, ax_c)
                                remapped_pending.append(
                                    ("check_consistent", p_idx_e, po_e, spec_e, cov_e)
                                )
                            elif entry[0] == "synth_carry":
                                _, p_idx_e, win_src_e, tm_e, fac_e = entry
                                if win_src_e[0] in ("axis_1mo", "axis_raw", "axis_div"):
                                    spec_t = win_src_e[1]
                                    new_d = old_dim_to_new_dim.get(spec_t[0], spec_t[0])
                                    win_src_e = (win_src_e[0], (new_d,) + spec_t[1:])
                                remapped_pending.append(
                                    ("synth_carry", p_idx_e, win_src_e, tm_e, fac_e)
                                )
                            elif entry[2][0] == "axis":
                                p_idx_e, yp_e, spec_e, cov_e, rem_e = entry
                                _, old_d, ax_mn, ax_mx, ax_c = spec_e
                                new_d = old_dim_to_new_dim.get(old_d, old_d)
                                remapped_pending.append(
                                    (
                                        p_idx_e,
                                        yp_e,
                                        ("axis", new_d, ax_mn, ax_mx, ax_c),
                                        cov_e,
                                        rem_e,
                                    )
                                )
                            else:
                                remapped_pending.append(entry)
                        pending_multidim = remapped_pending
                    if axes_changed:
                        situation = dict(situation)
                        if new_axes:
                            situation["axes"] = new_axes
                        else:
                            situation.pop("axes", None)
                        axes_list = new_axes if new_axes else None
                if pending_multidim and axes_list:
                    expected_sig = (
                        len(axes_list),
                        tuple(
                            int(dim[0]["count"])
                            for dim in axes_list
                            if isinstance(dim, list) and dim
                        ),
                        len(people),
                    )
                    _install_ltci_multidim_hook()
                    _PENDING_LTCI_MULTIDIM.set((expected_sig, pending_multidim))

            for var_key, marker_key in sparse_marker_pairs:
                all_periods = set()
                person_periods = {}
                for pid, p_data in people.items():
                    if not isinstance(p_data, dict) or var_key not in p_data:
                        continue
                    raw_v = p_data[var_key]
                    supplied = set()
                    if isinstance(raw_v, dict):
                        for raw_p, v in raw_v.items():
                            if v is None:
                                continue
                            try:
                                cp_s = str(pe_periods.period(str(raw_p)))
                            except Exception:
                                cp_s = str(raw_p)
                            if (
                                var_key == ltci_key
                                and (pid, cp_s) in ltci_carry_synthetic_pairs
                            ):
                                continue
                            supplied.add(cp_s)
                    elif raw_v is not None and default_period is not None:
                        try:
                            supplied.add(str(pe_periods.period(str(default_period))))
                        except Exception:
                            supplied.add(str(default_period))
                    person_periods[pid] = supplied
                    all_periods.update(supplied)
                if axes_list is not None:
                    for dim in axes_list:
                        if not isinstance(dim, list):
                            continue
                        for ax in dim:
                            if isinstance(ax, dict) and ax.get("name") == var_key:
                                ax_p = ax.get("period") or default_period
                                ax_idx = ax.get("index", 0)
                                if (
                                    ax_p is not None
                                    and isinstance(ax_idx, (int, np.integer))
                                    and not isinstance(ax_idx, bool)
                                    and 0 <= int(ax_idx) < len(person_keys)
                                ):
                                    try:
                                        cp = str(pe_periods.period(str(ax_p)))
                                    except Exception:
                                        cp = str(ax_p)
                                    if (
                                        var_key == ltci_key
                                        and cp in ltci_sentinel_periods
                                    ):
                                        continue
                                    all_periods.add(cp)
                                    person_periods.setdefault(
                                        person_keys[int(ax_idx)], set()
                                    ).add(cp)
                if all_periods:
                    expanded_periods = set(all_periods)
                    if var_key == ltci_key and ltci_carry_synthetic_pairs:
                        for _, synth_tm_s in ltci_carry_synthetic_pairs:
                            expanded_periods.add(synth_tm_s)
                    multi_strs_to_drop = set()
                    if (
                        var_key == ltci_key
                        and ltci_set_input_name == "set_input_divide_by_period"
                    ):
                        parsed_all = {}
                        for cp in all_periods:
                            try:
                                parsed_all[cp] = pe_periods.period(cp)
                            except Exception:
                                pass
                        has_any_1mo = any(
                            p_o.unit == "month" and p_o.size == 1
                            for p_o in parsed_all.values()
                        )
                        if has_any_1mo:
                            for m_cp, m_po in parsed_all.items():
                                if m_po.unit != "month":
                                    ms_c = _ltci_period_months(m_po)
                                    if len(ms_c) > 1:
                                        multi_strs_to_drop.add(m_cp)
                                        for m_obj in ms_c:
                                            expanded_periods.add(str(m_obj))
                            expanded_periods -= multi_strs_to_drop
                    elif var_key == "medicaid_ltss_csra":
                        parsed_all = {}
                        for cp in all_periods:
                            try:
                                parsed_all[cp] = pe_periods.period(cp)
                            except Exception:
                                pass
                        # Always expand every non-single-month CSRA span (both in
                        # people dicts and standalone axes) so per-person span
                        # precedence never depends on another person's inputs,
                        # dict key order, period aliases, or null entries.
                        for m_cp, m_po in parsed_all.items():
                            if m_po.unit != "month" or m_po.size > 1:
                                ms_c = _ltci_period_months(m_po)
                                if len(ms_c) > 1:
                                    multi_strs_to_drop.add(m_cp)
                                    for m_obj in ms_c:
                                        expanded_periods.add(str(m_obj))
                        if multi_strs_to_drop:
                            expanded_periods -= multi_strs_to_drop
                        def_cp_str = None
                        if default_period is not None:
                            try:
                                def_cp_str = str(pe_periods.period(str(default_period)))
                            except Exception:
                                def_cp_str = str(default_period)
                        people_keys_c = list(people.keys())
                        # Track the narrowest fixed-input span (dur_days, -start_ord)
                        # per (person_index, month_str) so broader CSRA axes never
                        # overwrite narrower fixed awards on the same person.
                        fixed_best_span = {}
                        for p_idx_c, pid_c in enumerate(people_keys_c):
                            p_data_c = people.get(pid_c)
                            if not isinstance(p_data_c, dict):
                                continue
                            if var_key not in p_data_c:
                                continue
                            raw_vc = p_data_c.get(var_key)
                            if raw_vc is None:
                                p_data_c.pop(var_key, None)
                                continue
                            if not isinstance(raw_vc, dict):
                                if def_cp_str is not None:
                                    raw_vc = {def_cp_str: raw_vc}
                                else:
                                    continue
                            resolved_items = []
                            unparsed_vc = {}
                            for rk_c, rv_c in raw_vc.items():
                                if rv_c is None:
                                    continue
                                try:
                                    ck_o = pe_periods.period(str(rk_c))
                                except Exception:
                                    unparsed_vc[rk_c] = rv_c
                                    continue
                                dur_days = (
                                    (ck_o.stop.date - ck_o.start.date).days
                                    if hasattr(ck_o.stop, "date")
                                    and hasattr(ck_o.start, "date")
                                    else 9999
                                )
                                start_ord = ck_o.start.year * 12 + ck_o.start.month
                                resolved_items.append(
                                    (dur_days, -start_ord, ck_o, rv_c)
                                )
                            # Narrowest span wins (single-month -> multi-month -> annual;
                            # latest start wins ties); canonical month keys everywhere.
                            resolved_items.sort(key=lambda it: (it[0], it[1]))
                            new_vc = dict(unparsed_vc)
                            for dur_d, neg_so, ck_o, rv_c in resolved_items:
                                span_key = (dur_d, neg_so)
                                if ck_o.unit == "month" and ck_o.size == 1:
                                    m_s = str(ck_o)
                                    if m_s not in new_vc:
                                        new_vc[m_s] = rv_c
                                        fixed_best_span[(p_idx_c, m_s)] = span_key
                                else:
                                    for m_obj in _ltci_period_months(ck_o):
                                        m_s = str(m_obj)
                                        if m_s not in new_vc:
                                            new_vc[m_s] = rv_c
                                            fixed_best_span[(p_idx_c, m_s)] = span_key
                            p_data_c[var_key] = new_vc
                        if multi_strs_to_drop and axes_list is not None:
                            # Precompute the winning CSRA axis span per
                            # (person_index, month_str) across ALL dimensions so
                            # parallel/overlapping axes resolve narrowest-first
                            # independently of declaration order and never
                            # overwrite a narrower fixed input on the same person.
                            ax_best_rank = {}
                            ax_seq = 0
                            for dim_c in axes_list:
                                if not isinstance(dim_c, list):
                                    continue
                                for ax_c in dim_c:
                                    if (
                                        isinstance(ax_c, dict)
                                        and ax_c.get("name") == var_key
                                    ):
                                        ax_seq += 1
                                        ax_p_c = ax_c.get("period") or default_period
                                        try:
                                            ax_po_c = pe_periods.period(str(ax_p_c))
                                        except Exception:
                                            continue
                                        ax_dur = (
                                            (
                                                ax_po_c.stop.date - ax_po_c.start.date
                                            ).days
                                            if hasattr(ax_po_c.stop, "date")
                                            and hasattr(ax_po_c.start, "date")
                                            else 9999
                                        )
                                        ax_so = (
                                            ax_po_c.start.year * 12
                                            + ax_po_c.start.month
                                        )
                                        ax_idx_c = int(ax_c.get("index", 0))
                                        ax_rank = (ax_dur, -ax_so, -ax_seq)
                                        ms_ax = (
                                            [ax_po_c]
                                            if (
                                                ax_po_c.unit == "month"
                                                and ax_po_c.size == 1
                                            )
                                            else _ltci_period_months(ax_po_c)
                                        )
                                        for m_obj in ms_ax:
                                            k_am = (ax_idx_c, str(m_obj))
                                            cur_r = ax_best_rank.get(k_am)
                                            if cur_r is None or ax_rank < cur_r:
                                                ax_best_rank[k_am] = ax_rank
                            new_csra_axes = []
                            csra_ax_changed = False
                            ax_seq = 0
                            for dim_c in axes_list:
                                if not isinstance(dim_c, list):
                                    new_csra_axes.append(dim_c)
                                    continue
                                new_dim_c = []
                                for ax_c in dim_c:
                                    if (
                                        isinstance(ax_c, dict)
                                        and ax_c.get("name") == var_key
                                    ):
                                        ax_seq += 1
                                        ax_p_c = ax_c.get("period") or default_period
                                        try:
                                            ax_po_c = pe_periods.period(str(ax_p_c))
                                            ax_cp_c = str(ax_po_c)
                                        except Exception:
                                            ax_po_c = None
                                            ax_cp_c = str(ax_p_c)
                                        if (
                                            ax_po_c is not None
                                            and ax_cp_c in multi_strs_to_drop
                                        ):
                                            ax_dur = (
                                                (
                                                    ax_po_c.stop.date
                                                    - ax_po_c.start.date
                                                ).days
                                                if hasattr(ax_po_c.stop, "date")
                                                and hasattr(ax_po_c.start, "date")
                                                else 9999
                                            )
                                            ax_so = (
                                                ax_po_c.start.year * 12
                                                + ax_po_c.start.month
                                            )
                                            ax_idx_c = int(ax_c.get("index", 0))
                                            ax_span = (ax_dur, -ax_so)
                                            ax_rank = (ax_dur, -ax_so, -ax_seq)
                                            for m_obj in _ltci_period_months(ax_po_c):
                                                m_s = str(m_obj)
                                                k_am = (ax_idx_c, m_s)
                                                fix_sp = fixed_best_span.get(k_am)
                                                if (
                                                    fix_sp is not None
                                                    and fix_sp < ax_span
                                                ):
                                                    continue
                                                if ax_best_rank.get(k_am) != ax_rank:
                                                    continue
                                                ax_copy = dict(ax_c)
                                                ax_copy["period"] = m_s
                                                new_dim_c.append(ax_copy)
                                            csra_ax_changed = True
                                            continue
                                    new_dim_c.append(ax_c)
                                if not new_dim_c and dim_c:
                                    # Batch 6 R60 P1 #1: Every month in this
                                    # CSRA axis dimension was shadowed by
                                    # narrower sweeps or fixed awards. Keep a
                                    # zero-effect placeholder on a monthly-reset
                                    # sentinel (1900-01, cleaned up right after
                                    # expand_axes) so Core preserves the exact
                                    # Cartesian dimension count without EVER
                                    # overwriting winning CSRA sweeps or Core
                                    # expression strings like "45000 + 1".
                                    ax0 = dim_c[0]
                                    ax_const = dict(ax0)
                                    va_used_ps = set()

                                    def _add_va_used(p_raw_u):
                                        if p_raw_u is None:
                                            return
                                        s_u = str(p_raw_u).strip()
                                        if not s_u:
                                            return
                                        va_used_ps.add(s_u)
                                        try:
                                            p_u = pe_periods.period(s_u)
                                            va_used_ps.add(str(p_u))
                                            cur_d = p_u.start
                                            stop_d = p_u.stop
                                            if cur_d is not None and stop_d is not None:
                                                y_u, m_u = cur_d.year, cur_d.month
                                                ey_u, em_u = stop_d.year, stop_d.month
                                                steps_u = 0
                                                while (y_u, m_u) <= (
                                                    ey_u,
                                                    em_u,
                                                ) and steps_u < 240:
                                                    va_used_ps.add(
                                                        f"{y_u:04d}-{m_u:02d}"
                                                    )
                                                    m_u += 1
                                                    if m_u > 12:
                                                        m_u = 1
                                                        y_u += 1
                                                    steps_u += 1
                                        except Exception:
                                            pass

                                    for _d_chk in axes_list:
                                        if isinstance(_d_chk, list):
                                            for _a_chk in _d_chk:
                                                if (
                                                    isinstance(_a_chk, dict)
                                                    and _a_chk.get("name")
                                                    == "medicaid_ltss_va_aid_and_attendance_income"
                                                ):
                                                    _ap_chk = (
                                                        _a_chk.get("period")
                                                        or default_period
                                                    )
                                                    _add_va_used(_ap_chk)
                                    for _pd_chk in people.values():
                                        if isinstance(_pd_chk, dict):
                                            _va_v = _pd_chk.get(
                                                "medicaid_ltss_va_aid_and_attendance_income"
                                            )
                                            if isinstance(_va_v, dict):
                                                for _vk in _va_v:
                                                    _add_va_used(_vk)
                                            elif _va_v is not None:
                                                _add_va_used(default_period)
                                    sent_p = None
                                    for _yr_s in range(1900, 1800, -1):
                                        for _mo_s in range(1, 13):
                                            _cand_s = f"{_yr_s:04d}-{_mo_s:02d}"
                                            if _cand_s not in va_used_ps:
                                                sent_p = _cand_s
                                                break
                                        if sent_p is not None:
                                            break
                                    if sent_p is None:
                                        sent_p = "1800-01"
                                    ax_const["name"] = (
                                        "medicaid_ltss_va_aid_and_attendance_income"
                                    )
                                    ax_const["period"] = sent_p
                                    ax_const["min"] = 0.0
                                    ax_const["max"] = 0.0
                                    new_dim_c.append(ax_const)
                                    _CSRA_SENTINEL_PERIOD.set(sent_p)
                                new_csra_axes.append(new_dim_c)
                            if csra_ax_changed:
                                axes_list = new_csra_axes
                                axes_changed = True
                    for pid, p_data in people.items():
                        if not isinstance(p_data, dict):
                            continue
                        supplied = person_periods.get(pid, set())
                        if (
                            var_key in (ltci_key, "medicaid_ltss_csra")
                            and multi_strs_to_drop
                        ):
                            supplied_expanded = {
                                sp_s
                                for sp_s in supplied
                                if sp_s not in multi_strs_to_drop
                            }
                            for sp_s in supplied:
                                if sp_s in multi_strs_to_drop:
                                    try:
                                        sp_o = pe_periods.period(sp_s)
                                        for m_obj in _ltci_period_months(sp_o):
                                            supplied_expanded.add(str(m_obj))
                                    except Exception:
                                        pass
                        else:
                            supplied_expanded = supplied
                        m_dict = {}
                        explicit_m_keys = set()
                        raw_m_val = p_data.get(marker_key)
                        if isinstance(raw_m_val, (bool, np.bool_)):
                            for cp in expanded_periods:
                                m_dict[cp] = bool(raw_m_val)
                                explicit_m_keys.add(cp)
                        elif isinstance(raw_m_val, dict):
                            # Expand annual/multi-month explicit marker keys
                            # first, then let exact month keys override them.
                            _exact_m_entries = []
                            for mk_k, mk_v in raw_m_val.items():
                                if mk_v is None:
                                    continue
                                try:
                                    mk_p = pe_periods.period(str(mk_k))
                                    mk_ck = str(mk_p)
                                except Exception:
                                    mk_p = None
                                    mk_ck = str(mk_k)
                                if mk_p is not None and (
                                    mk_p.unit != pe_periods.MONTH or mk_p.size != 1
                                ):
                                    for m_obj in _ltci_period_months(mk_p):
                                        ms = str(m_obj)
                                        m_dict[ms] = bool(mk_v)
                                        explicit_m_keys.add(ms)
                                else:
                                    _exact_m_entries.append((mk_ck, mk_v))
                            for mk_ck, mk_v in _exact_m_entries:
                                m_dict[mk_ck] = mk_v
                                explicit_m_keys.add(mk_ck)
                        for cp in expanded_periods:
                            if cp not in explicit_m_keys:
                                m_dict[cp] = cp in supplied_expanded
                        p_data[marker_key] = m_dict
            if axes_changed and axes_list is not None:
                situation["axes"] = axes_list
        situation = _mark_ltss_explicit_marital_separation_inputs(
            situation, default_period
        )
        return preprocess_ltss_mn_situation(
            situation, default_period, tax_benefit_system=self
        )

    def __init__(
        self,
        reform: tuple | None = None,
        start_instant: Annotated[
            str, "ISO date format YYYY-MM-DD"
        ] = DEFAULT_START_DATE,
        spm: dict | None = None,
    ):
        super().__init__(entities, reform=reform)
        # Core has loaded only the model's own variables so far; the checks
        # for a reformed variable compare against these classes.
        record_model_variable_classes(self)
        self.spm_forecast_provider = create_spm_provider(spm)
        self.add_variables(*build_policyengine_variables())
        self.load_parameters(COUNTRY_DIR / "parameters")
        self.add_abolition_parameters()
        self.parameters = set_irs_uprating_parameter(self.parameters)
        self.parameters = homogenize_parameter_structures(
            self.parameters, self.variables
        )
        self.parameters = propagate_parameter_metadata(self.parameters)
        self.parameters = interpolate_parameters(self.parameters)
        add_per_capita_parameters_for_parameter_uprating(self.parameters)
        self.parameters = uprate_parameters(self.parameters)
        self.parameters = propagate_parameter_metadata(self.parameters)
        add_default_uprating(self)

        # Backdated before any reform is applied. Backdating copies each
        # parameter's earliest value back to the start of FIRST_MODELED_YEAR,
        # so on a parameter first dated after that it would copy a reform
        # value that starts on or before that first date back to that year,
        # and a reform ending before that date would leave the years between
        # the two undefined.
        self.parameters = backdate_parameters(
            self.parameters, first_instant=f"{FIRST_MODELED_YEAR}-01-01"
        )

        # Preserve the processed current-law path before user reforms can
        # remove/change the payroll cap. Owners' draw can keep this ceiling
        # independently or explicitly select no ceiling; the employer payroll
        # tax response holds employer cost at current-law taxes on it.
        for path, label in CURRENT_LAW_PAYROLL_CAP_COPIES.items():
            copy = self.parameters.gov.irs.payroll.social_security.cap.clone()
            copy.name = path
            copy.metadata.update(label=label, economy=False)
            copy.metadata.pop("uprating", None)
            parent, _, child = path.rpartition(".")
            self.parameters.get_child(parent).add_child(child, copy)

        # Nothing above depends on the reform. A system built without one
        # records its policy as it stands here, before the structural reforms,
        # the per-state variables and the per-capita series, so that a reform
        # system can be derived from it by running only the steps below. An
        # empty reform counts as a reform here, as it does for a simulation,
        # which derives its system whenever its reform is not None.
        if reform is not None:
            self._apply_reforms(reform, start_instant)
            self._unreformed_build = None
            return
        variables_before_reforms = dict(self.variables)
        total_uprated_variables = {
            name: variable.clone()
            for name, variable in variables_before_reforms.items()
            if is_national_total_path(variable.uprating, self.parameters)
        }
        series_before = derived_per_capita_series(self.parameters)
        series_copies = {
            path: detached_copy(series) for path, series in series_before.items()
        }
        child_order_before = {
            parent_path: tuple(self.parameters.get_child(parent_path).children)
            for parent_path in {path.rpartition(".")[0] for path in series_before}
        }
        self._apply_reforms(reform, start_instant)
        series_after = derived_per_capita_series(self.parameters)
        series_replaced = {
            path: series_copies[path]
            for path, series in series_before.items()
            if series_after.get(path) is not series
        }
        self._unreformed_build = UnreformedBuild(
            variables_before_reforms=variables_before_reforms,
            total_uprated_variables=total_uprated_variables,
            per_capita_series_added=frozenset(
                series_after.keys() - series_before.keys()
            ),
            per_capita_series_replaced=series_replaced,
            per_capita_parent_child_order={
                parent_path: child_order_before[parent_path]
                for parent_path in {path.rpartition(".")[0] for path in series_replaced}
            },
            per_capita_parent_children={
                parent_path: frozenset(self.parameters.get_child(parent_path).children)
                for parent_path in {path.rpartition(".")[0] for path in series_replaced}
            },
            variables=dict(self.variables),
        )

    def _apply_reforms(self, reform, start_instant):
        """Apply ``reform`` and the structural reforms to processed policy.

        These are the steps of construction that depend on the reform, so
        ``derive_reform_system`` runs them on a copy of an unreformed system.
        """
        if reform is not None:
            # Core applies the reform once more after a simulation loads its
            # data, and rebuilds the per-capita series after each reform it
            # applies. Rebuild the series that exist after each reform here
            # too (``apply_reform_set``), so every application reads the same
            # series and this system, which ages a dataset, holds what that
            # last application gives.
            # Keyed to this system: a copy taken during construction carries
            # the instance dictionary but is not being constructed.
            self.__dict__["_refreshing_series_in_construction"] = id(self)
        try:
            if reform:
                # Applied after the parameter processing pipeline so that
                # values a reform inserts at future dates cannot act as defined
                # values during uprating/interpolation, which would freeze the
                # years between the last legislated value and the reform start
                # at the last legislated nominal value (issue #9075) — and
                # before structural-reform detection, which reads reformed
                # parameter values. ``apply_reform_set`` refuses a write to a
                # derived series in this first application: the second, below,
                # follows a reset of every ``modified`` flag, and a reform may
                # find nothing left to write.
                self.apply_reform_set(reform)
                # Backdates parameters the reform added or replaced, as before.
                # Those it only updated already have a value dated by the start
                # of FIRST_MODELED_YEAR, and ``Parameter.update`` never removes
                # values dated before the period it sets, so they keep it.
                self.parameters = backdate_parameters(
                    self.parameters, first_instant=f"{FIRST_MODELED_YEAR}-01-01"
                )

            structural_reform = create_structural_reforms_from_parameters(
                self.parameters, start_instant
            )
            if reform is None:
                reform = ()
            reform = (reform, structural_reform)

            for parameter in self.parameters.get_descendants():
                parameter.modified = False

            self.apply_reform_set(reform)
        finally:
            self.__dict__.pop("_refreshing_series_in_construction", None)

        self.add_variables(*create_50_state_variables())

        # Last, so reforms to a national total or to the population series
        # reach the per-capita series the variables uprate by.
        add_per_capita_uprating(self, keep_unchanged=False)
        self._per_capita_uprating_built = True

    def can_derive_reform_systems(self) -> bool:
        """Whether ``derive_reform_system`` gives what a full rebuild would.

        Only a system built without a reform, and changed in neither its
        variable registry nor its parameters since, holds the policy that
        construction reaches before it applies a reform. A clone drops the
        record of the build (``clone_spm_system``); a shallow copy that still
        reads the same registry objects and tree keeps it, and derives the
        same system. A subclass with its own constructor may build more than
        ``_apply_reforms`` gives a derived system, so it is rebuilt.

        The check sees every change to the variable registry, and every
        parameter change made through ``Parameter.update``, which marks the
        parameter and its ancestors modified; reform dictionaries and most
        ``modify_parameters`` modifiers change parameters that way. It does
        not see changes that mark nothing: nodes added or replaced with
        ``add_child``, ``_replace_child`` or ``merge`` (by a modifier, or by
        ``load_extension`` for an extension's parameters), assignments to
        ``values_list[i].value``, and edits to metadata or to a variable's
        attributes. A reform system derived afterwards includes
        such changes, as every simulation that shares this system's policy
        already does; a full rebuild would not. Detecting them would need a
        comparison of the whole tree on every derivation (measured at 0.7 to
        1.6 s, against about 2.75 s for the derivation). The exception is the
        few nodes derivation itself undoes the per-capita step on: if a series
        the build added or refreshed, or the set of children of a node holding
        a refreshed one, has changed, the system is rebuilt.
        """
        build = self.__dict__.get("_unreformed_build")
        if build is None:
            return False
        if type(self).__init__ is not CountryTaxBenefitSystem.__init__:
            return False
        if self.variables.keys() != build.variables.keys() or any(
            self.variables[name] is not variable
            for name, variable in build.variables.items()
        ):
            return False
        # Derivation removes the per-capita series the build added and
        # restores those it refreshed, so those nodes must be as it left them.
        if not per_capita_nodes_unchanged(
            self.parameters,
            build.per_capita_series_added | build.per_capita_series_replaced.keys(),
            build.per_capita_parent_children,
        ):
            return False
        # Construction leaves every parameter unmodified, and
        # ``Parameter.update`` marks what it changes. A node added after
        # construction has no flag at all: an unmarked change, like those
        # the docstring lists.
        return not any(
            getattr(parameter, "modified", False)
            for parameter in self.parameters.get_descendants()
        )

    def derive_reform_system(
        self,
        reform,
        start_instant: Annotated[
            str, "ISO date format YYYY-MM-DD"
        ] = DEFAULT_START_DATE,
        spm: dict | None = None,
    ) -> "CountryTaxBenefitSystem":
        """The system ``CountryTaxBenefitSystem(reform, start_instant, spm)``
        builds, without loading or processing any parameter or variable file.

        Construction loads about 12,000 parameter files and 12,300 variable
        files and then homogenizes, interpolates, uprates and backdates the
        tree, none of which depends on the reform. So copy this system's
        processed parameters and its variable registry from before the
        structural reforms, and run only the steps that follow
        (``_apply_reforms``): apply the reform, detect the structural reforms
        from the reformed parameters at ``start_instant``, add the per-state
        variables and rebuild the per-capita uprating series.

        Like core's ``Reform(baseline)``, this clones the parameter tree and
        copies the variable dictionary, but the result is a
        ``CountryTaxBenefitSystem``. A core ``Reform`` takes its class
        attributes and methods from ``TaxBenefitSystem`` instead, which drops
        ``auto_carry_over_input_variables`` and this class's ``clone`` and
        ``modify_parameters``.

        Variable objects are shared with this system, as ``share_spm_policy``
        shares them with every ordinary simulation: each core operation a
        reform performs on a variable binds a new object to the name. The
        exceptions are the variables that uprate by a national total, which
        the per-capita step changes in place: those are fresh copies of the
        recorded ones.

        Edits written directly into this system's objects, bypassing the
        methods that mark parameters modified, carry over into the derived
        system (see ``can_derive_reform_systems``). The exception is a
        per-capita series the build added or refreshed: derivation removes or
        restores it, so a ``national_total: false`` marker written onto it
        would not reach the derived system. Such a system raises instead of
        deriving, whatever the reform, since what the reform uprates by is
        not known before it is applied. A marker on the series' total, or on
        a node above, stays in the copied tree, where the per-capita step
        judges it against what the reformed system uprates by.
        """
        if not self.can_derive_reform_systems():
            raise ValueError(
                "Only a system built without a reform, and unchanged since, "
                "can derive reform systems; build CountryTaxBenefitSystem("
                "reform=...) instead."
            )
        build = self._unreformed_build
        # Derivation removes or restores these series below, before
        # ``add_per_capita_uprating`` checks them, so check a marker on the
        # series themselves here. One on a total or a node above stays in the
        # copy, for the per-capita step to check.
        current = _tree_without_detaching(self)
        marked = sorted(
            path
            for path in build.per_capita_series_added
            | build.per_capita_series_replaced.keys()
            if carries_marker_itself(current, path)
        )
        if marked:
            raise ScoringOnlyUpratingError(
                f"{', '.join(marked)}: a per-capita series this system built "
                f"now carries '{NATIONAL_TOTAL_MARKER}: false'. Nothing may "
                "uprate by a series so marked, and deriving a reform system "
                "would remove or replace the series before the per-capita step "
                "checks it. Mark its total instead."
            )
        derived = plain_policy_copy(self)
        derived._unreformed_build = None
        # A simulation may have bound this system as its own; the derived
        # system is not bound to any simulation yet.
        derived.__dict__.pop("simulation", None)
        # Core's clone copies the root node's attributes, including the mark
        # that another system reads this tree and any tracer a traced request
        # wrote there. A tree loaded from files has no mark (which reads as
        # unshared) and no tracer.
        parameters = self.parameters.clone()
        parameters.__dict__.pop(SHARED_TREE_MARK, None)
        parameters.trace = False
        parameters.tracer = None
        parameters.branch_name = None
        # In the default build, the per-capita step that ends construction is
        # the only step after the recorded point that changes the tree: it
        # adds series and refreshes some that parameter uprating built. Undo
        # both, so a reform sees the series a full rebuild has when it
        # applies the reform.
        for path in build.per_capita_series_added:
            remove_per_capita_series(parameters, path)
        for path, earlier in build.per_capita_series_replaced.items():
            restore_per_capita_series(parameters, path, detached_copy(earlier))
        for parent_path, order in build.per_capita_parent_child_order.items():
            restore_child_order(parameters, parent_path, order)
        derived.parameters = parameters
        derived._parameters_at_instant_cache = {}
        derived.variables = dict(build.variables_before_reforms)
        # Fresh copies each time: the per-capita step points them at the
        # per-capita series in place, and a reform's ``update_variable``
        # inherits the national total from them as it does in a full rebuild.
        derived.variables.update(
            (name, variable.clone())
            for name, variable in build.total_uprated_variables.items()
        )
        bind_private_entities(derived)
        derived.spm_forecast_provider = create_spm_provider(spm)
        derived.modelled_policies = deepcopy(self.modelled_policies)
        derived.variable_module_metadata = dict(self.variable_module_metadata)
        # Construction applies the reform before it builds the per-capita
        # series, so ``modify_parameters`` must not rebuild them midway.
        derived._per_capita_uprating_built = False
        derived._apply_reforms(reform, start_instant)
        return derived

    def modify_parameters(self, modifier_function):
        """Apply a modifier on an owned tree and rebuild derived per-capita
        series, deferring the rebuild to the enclosing reform if any.

        A modifier the per-capita step rejects (``ScoringOnlyUpratingError``)
        has already changed the tree. As with other refused reforms, the
        rejected policy is neither the policy before the reform nor the
        reform: build a new simulation. A simulation that borrowed the
        shared default tree gets a private copy as the reform first writes,
        so the shared tree is not changed, and fresh calculations still check
        their variable's uprating (``ScoringOnlyUpratingCheck``).
        """
        tree = _tree_without_detaching(self)
        # Core installs whatever tree the modifier returns. Unless that is
        # the tree core handed it, refuse it before any series is rebuilt on
        # it: it can be a tree other systems read (``own_installed_tree``).
        watched, handed = watch_modifier(modifier_function)
        if not getattr(self, "_per_capita_uprating_built", False):
            # During construction ``apply_reform_set`` checks the reform this
            # modifier belongs to, and the series are built afterwards.
            result = super().modify_parameters(watched)
            own_installed_tree(self, tree, handed)
            return result
        modify = super().modify_parameters

        def modify_on_own_tree():
            result = modify(watched)
            own_installed_tree(self, tree, handed)
            return result

        # Part of a reform being applied (a series check is open): whatever
        # applies that reform (``apply_reform_set``, ``PerCapitaReformMixin``)
        # rebuilds the series once all of it has applied. Rebuilding here
        # would make a total or population the reform sets afterwards look
        # like a write to the series, and would replace a write the reform
        # made before this call before the check around the reform could see
        # it. ``apply_reform_set`` defers in the same way.
        within_reform = _open_series_checks(self) > 0
        # Core's ``modify_parameters`` also takes a reform dictionary, which
        # can be refused by key before it writes anything.
        result = apply_refusing_series_writes(
            self,
            modifier_function if isinstance(modifier_function, dict) else None,
            modify_on_own_tree,
        )
        if not within_reform:
            # Reforms applied after init (core's Simulation applies the
            # reform once more) must reach the derived per-capita series too.
            _own_retargeted_variables(self)
            # A tree other than the one in place before gets back the series
            # that one held (``refresh_per_capita_series_after_reform``);
            # ``own_installed_tree`` admits one only if core handed it to the
            # modifier.
            replaced = tree if _tree_without_detaching(self) is not tree else None
            add_per_capita_uprating(self, add_missing=False, replaced=replaced)
        return result

    def apply_reform_set(self, reform):
        tree = _tree_without_detaching(self)
        if isinstance(reform, tuple):
            # Refuse a reform dictionary in any member by key before any
            # member applies. Then apply each member through this method, as
            # core does, but open no check around the tuple: a member applied
            # outside any reform is then a whole reform, checked on its own
            # and followed by a rebuild, so a later member reads the series an
            # earlier one moved.
            refuse_series_keys(tree, reform)
            for member in reform:
                self.apply_reform_set(member)
            return None
        # Called from inside another reform's ``apply`` (a series check is
        # open): leave the series to whatever applies that reform, which
        # rebuilds them once all of it has applied, for the reasons given in
        # ``modify_parameters``.
        within_reform = _open_series_checks(self) > 0
        apply = super().apply_reform_set

        def apply_on_own_tree():
            result = apply(reform)
            # A tree the reform put in place itself (``self.parameters =
            # tree``) may be another system's: refuse it, in construction or
            # after, before any series is rebuilt on it.
            refuse_unowned_tree(self, tree)
            return result

        result = apply_refusing_series_writes(self, reform, apply_on_own_tree)
        if within_reform:
            return result
        if self.__dict__.get("_refreshing_series_in_construction") == id(self):
            # Construction: rebuild the series that exist, as core's
            # application after construction does, and leave the variables
            # to the per-capita step that ends construction.
            if refresh_existing_per_capita_series(_tree_without_detaching(self)):
                self._parameters_at_instant_cache = {}
        else:
            # Core applies a dict reform with ``Parameter.update`` rather than
            # through ``modify_parameters``, so rebuild the per-capita series
            # here too: a simulation built with ``tax_benefit_system=`` and
            # ``reform=`` gets its reform this way, after construction.
            refresh_per_capita_series_after_reform(self, tree)
        return result

    def load_variable(self, variable_class, update=False):
        """Register a variable, rejecting scoring-only uprating paths and
        retargeting a new input to its existing per-capita series.

        Every registration passes through here, including a variable-only
        reform on a built system that requires no rebuild of a shared tree.
        Read the tree without taking a private copy. A rejected variable
        leaves the registry as it was.
        """
        name = variable_class.__name__
        replaced = self.variables.get(name)
        variable = super().load_variable(variable_class, update=update)
        if not variable.uprating:
            return variable
        parameters = _tree_without_detaching(self)
        if parameters is None:
            # Variables load before parameters during construction;
            # ``add_per_capita_uprating`` checks them at the end of the build.
            return variable
        try:
            check_no_scoring_only_uprating(
                parameters, {f"Variable {name}": variable.uprating}
            )
            if getattr(self, "_per_capita_uprating_built", False):
                _retarget_declared_input(self, variable)
        except ValueError:
            if replaced is None:
                del self.variables[name]
            else:
                self.variables[name] = replaced
            raise
        return variable

    def clone(self):
        return clone_spm_system(self)


def _own_retargeted_variables(policy) -> None:
    """Give ``policy`` its own copy of each input variable that
    ``add_per_capita_uprating`` will point at a per-capita series.

    It retargets those variables in place, and a system that borrows another
    system's policy shares that system's variable objects.
    """
    for name in total_uprated_inputs(policy.variables, _tree_without_detaching(policy)):
        policy.variables[name] = policy.variables[name].clone()


def _retarget_declared_input(policy, variable) -> None:
    """Point ``variable``, just loaded on a built system, at the per-capita
    series of the national total it uprates by, if it is an input and the
    tree holds that series.

    It writes only ``variable``, which ``load_variable`` has just constructed,
    and reads a borrowed tree without taking a private copy. An input whose
    total has no derived series keeps the total: building one would mean
    copying a tree that branches may share, and a branch follows its parent
    onto a copy only while the parent applies a reform.
    """
    total = variable.uprating
    tree = _tree_without_detaching(policy)
    if not is_national_total_path(total, tree) or not variable.is_input_variable():
        return
    series = derived_series_path(tree, total)
    if series is not None:
        variable.uprating = series


def _retarget_inputs_in_place(policy, inputs) -> dict[str, str]:
    """Point each of ``inputs`` (name to the national total it uprates by) at
    the total's derived per-capita series in ``policy``'s tree, on a copy of
    the variable, writing nothing to the tree. Returns the inputs whose total
    has no derived series, which keep the total.

    A branch shares the registry but can hold another tree, so this relies on
    that tree holding the same series: it starts as this tree, and a tree a
    reform puts in place of another keeps that tree's series
    (``refresh_per_capita_series_after_reform``).
    """
    tree = _tree_without_detaching(policy)
    left = {}
    for name, total in inputs.items():
        series = derived_series_path(tree, total)
        if series is None:
            left[name] = total
            continue
        variable = policy.variables[name].clone()
        variable.uprating = series
        policy.variables[name] = variable
    return left


def _written_series(policy, tree, before) -> dict[str, str]:
    """The derived series the reform just applied to ``policy`` wrote.

    ``tree`` is the tree ``policy`` held before the reform; ``before`` a copy
    of its series, or None when ``tree`` is shared and the reform reaches it
    through a copy-on-write clone. A reform that reads the clone and then
    puts ``tree`` back writes to ``tree`` unseen: it is not compared here
    (``refuse_unowned_tree``). Series are compared by value, which catches
    writes that mark nothing (an assignment to ``values_list``, a modifier
    that returns another tree) as well as ``Parameter.update``. A path that held a series
    and now holds a node without its ``derived_from`` mark, whether the reform
    removed the mark or put another node there, counts as written
    (``displaced_per_capita_series``). Nothing rebuilds a series
    while the reform applies (``_open_series_checks``), so a write is still
    in place when this compares. On a built system a series the reform marked
    with ``Parameter.update`` is a write too, even at the value it had, as
    for a supplied system (``refuse_direct_writes``); during construction,
    processing and backdating mark parameters too, so only values count
    there.
    """
    after = _tree_without_detaching(policy)
    if before is None and after is tree:
        # A shared tree is reached through a copy. One a reform put back
        # after that copy is not compared (``refuse_unowned_tree``).
        return {}
    earlier = before if before is not None else derived_per_capita_series(tree)
    copied_from = []
    if after is not tree:
        # Core's ``Reform.modify_parameters`` puts a copy of the reform's
        # baseline tree in place of the reform's own.
        baseline = _tree_without_detaching(policy.__dict__.get("baseline"))
        if baseline is not None:
            copied_from.append(derived_per_capita_series(baseline))
    written = written_per_capita_series(after, earlier, *copied_from)
    if getattr(policy, "_per_capita_uprating_built", False):
        written.update(newly_marked_per_capita_series(after, earlier))
    return written


def apply_refusing_series_writes(policy, reform, apply):
    """Apply a reform to ``policy`` by calling ``apply``, refusing a write to a
    derived per-capita series; return what ``apply`` returns.

    The series are rebuilt from their totals after every reform, so a value a
    reform set on one would be replaced without notice. A reform dictionary in
    ``reform`` that names one is refused before ``apply`` runs
    (``refuse_series_keys``), so none of that reform applies. Any other write
    is found once the reform has applied, by comparing the series with their
    state before (``_written_series``), and raises ``DerivedSeriesWriteError``.
    Core applies each member of a tuple through the same hook, so a tuple is
    checked here by key only, and each member as it applies.

    Nothing a reform applied is undone, refused or not: ``policy`` keeps it,
    and should be discarded after a refusal. A policy that borrows a shared
    tree (``SharedParameterPolicy``) writes to a private copy taken when the
    reform first reads its parameters, and a simulation hands that copy to
    its branches only after a reform applies, so the lender and the
    simulations sharing the tree keep their tree and its values.

    While a check is open, a ``modify_parameters`` inside the reform leaves
    the series to the rebuild that follows the whole reform
    (``_open_series_checks``), so every series this check compares is one the
    reform found or wrote. When a check inside the reform refuses one series,
    this check names every series the reform wrote. The caller rebuilds after
    a reform that applies. When the reform fails, refused or not, the
    outermost check drops ``policy``'s cached parameter views
    (``_drop_parameter_views``) and, on a built system, rebuilds the series
    from the totals and population the tree keeps
    (``refresh_per_capita_series_after_reform``), so ``policy`` reads its
    parameters as after a reform that applies. If the reform left a foreign
    tree in place, the ownership check raises ``ForeignParameterTreeError``
    from the reform's own error before rebuilding (``refuse_tree_after_failure``).
    An existing foreign-tree refusal is passed through without a rebuild.
    Construction builds series last, so a failure during construction
    propagates the reform's own error. A policy whose series were never built
    also skips the refresh here. ``PerCapitaReformMixin.apply_reform`` checks
    such a policy's tree after a failure itself.
    """
    tree = _tree_without_detaching(policy)
    refuse_series_keys(tree, reform)
    copy_on_write = (
        isinstance(policy, SharedParameterPolicy)
        and policy.detaching_shared_parameters
        and tree_is_shared(tree)
    )
    checks = not isinstance(reform, tuple)
    before = per_capita_series_state(tree) if checks and not copy_on_write else None
    open_checks = _open_series_checks(policy)
    policy.__dict__[OPEN_SERIES_CHECKS] = (id(policy), open_checks + 1)
    try:
        try:
            result = apply()
        except DerivedSeriesWriteError as inner:
            # A check inside the reform (a ``modify_parameters`` or
            # ``apply_reform_set`` in its ``apply``) names only what it saw.
            written = _written_series(policy, tree, before) if checks else {}
            if written.keys() - inner.written.keys():
                raise DerivedSeriesWriteError({**written, **inner.written}) from inner
            raise
        if checks:
            written = _written_series(policy, tree, before)
            if written:
                raise DerivedSeriesWriteError(written)
    except Exception as error:
        if open_checks == 0:
            _drop_parameter_views(policy, tree)
            # A tree in place that this system did not put there is refused
            # before any rebuild, so nothing is rebuilt on it. A reform that
            # failed for its own reason is refused for the tree too, with its
            # own error as the cause, so the caller learns to discard this
            # system.
            refuse_tree_after_failure(
                error, refresh_per_capita_series_after_reform, policy, tree
            )
        raise
    finally:
        policy.__dict__[OPEN_SERIES_CHECKS] = (id(policy), open_checks)
    return result


def _drop_parameter_views(policy, tree) -> None:
    """Empty the parameter views ``policy`` has cached, after a reform that
    failed.

    A view keeps a child's value once it has read it, so a view read before
    the reform wrote in place would still give the old value. A policy that
    borrowed a shared tree (``tree``) reached it through a private copy, so
    its views of ``tree`` still hold, and they can be its lender's own
    (``share_spm_policy`` and a branch share the cache with the tree). If it
    still holds ``tree``, they are kept. A reform that read the copy and then
    put ``tree`` back can have written to ``tree`` itself; its views, and the
    lender's, are kept then too (a known limit: ``refuse_unowned_tree``). If the
    reform put another tree in place, the policy already caches views in a
    cache of its own: taking the copy, setting ``parameters`` to another
    tree and core's ``modify_parameters`` each give it an empty one, so the
    lender's holds no view of that tree. The policy gets another empty cache
    here, and the lender's is left as it is.
    """
    if isinstance(policy, SharedParameterPolicy) and tree_is_shared(tree):
        if _tree_without_detaching(policy) is not tree:
            policy._parameters_at_instant_cache = {}
        return
    cache = getattr(policy, "_parameters_at_instant_cache", None)
    if cache:
        cache.clear()


OPEN_SERIES_CHECKS = "_open_series_checks"


def _open_series_checks(policy) -> int:
    """How many ``apply_refusing_series_writes`` calls are applying a reform to
    ``policy`` right now.

    The count is stored with ``policy``'s identity: core's ``clone`` and
    ``copy`` copy a system's instance dictionary, and a copy taken while a
    check is open must not inherit it.
    """
    owner, count = policy.__dict__.get(OPEN_SERIES_CHECKS, (None, 0))
    return count if owner == id(policy) else 0


def refresh_per_capita_series_after_reform(policy, tree_before=None) -> bool:
    """Rebuild a built system's derived per-capita series after a reform.

    Construction builds the series last, and ``modify_parameters`` rebuilds
    them. Two other routes change parameters without either:
    ``Reform.from_dict`` writes each value with ``Parameter.update``, and
    ``Simulation.apply_reform`` calls a reform's ``apply`` on the system
    directly. Both end here, after ``apply_refusing_series_writes`` has
    checked the reform. Returns whether any series changed.

    A system that borrows another system's tree (``SharedParameterPolicy``)
    takes a private copy the first time a reform reads its parameters. One
    that still holds the shared tree it held before the reform
    (``tree_before``) read none, so changed none, and is left alone: reading
    the tree to check would take the copy, which every structural reform a
    simulation re-applies would then pay for. (A reform that read the copy
    and then put ``tree_before`` back also holds it again, and its writes to
    it after that are not seen here: ``refuse_unowned_tree``.) A tree put in
    place of ``tree_before`` that this system did not put in place itself (a
    copy-on-write clone, or a tree a ``modify_parameters`` call vetted) was
    assigned by the reform, and may be another system's: it is refused before
    any series is rebuilt (``refuse_unowned_tree``). The routes that apply a
    reform refuse it as the reform returns; this is the last check before a
    rebuild.

    A tree put in place of ``tree_before`` also gets back every series
    ``tree_before`` held that it lacks, whether or not an input reads it now.
    A branch shares its parent's variable registry but can hold another tree,
    so a series dropped from the branch's tree could later be read through an
    input the parent points at it on the parent's tree.
    """
    if not getattr(policy, "_per_capita_uprating_built", False):
        return False
    tree = _tree_without_detaching(policy)
    if (
        isinstance(policy, SharedParameterPolicy)
        and policy.shares_parameters
        and (tree_before is None or tree is tree_before)
    ):
        if not isinstance(policy, CountryTaxBenefitSystem):
            # A core ``Reform`` instance's class has no ``load_variable``
            # hook, so point the inputs its reforms declare here.
            _retarget_inputs_in_place(
                policy, total_uprated_inputs(policy.variables, tree)
            )
        # A policyengine-us system's inputs were pointed at the per-capita
        # series as they loaded (``load_variable``).
        return False
    if tree_before is not None and tree is not tree_before:
        refuse_unowned_tree(policy, tree_before)
    _own_retargeted_variables(policy)
    # After construction, refresh only the series the tree holds, any an
    # input already reads and, on a tree a reform put in place, any the
    # replaced tree held: branches share this system's variables but not
    # always its tree.
    replaced = (
        tree_before if tree_before is not None and tree is not tree_before else None
    )
    changed = add_per_capita_uprating(policy, add_missing=False, replaced=replaced)
    if changed:
        # Branches that adopt this tree hold this same cache, so empty it
        # rather than replace it.
        policy._parameters_at_instant_cache.clear()
    return changed


def refuse_supplied_instance_writes(policy) -> None:
    """Raise if a supplied core ``Reform`` instance's own ``apply``, or that
    of an instance it was built on, wrote a derived series: an assignment, a
    removed ``derived_from`` mark or an unmarked node at a series' path
    (``written_per_capita_series``).

    Core builds such an instance before policyengine-us sees it, but each
    instance keeps the system it was built from (its ``baseline``). So each
    link of the chain is compared with its baseline's series as they are
    now: a series that went stale because the instance reformed a total or
    the population still equals its baseline's, and one rebuilt on an
    earlier link is that link's starting point for the next. A series that
    changed on a baseline after the instance was built (a reform applied to
    it, or a rebuild) equals neither, so that instance is refused even if it
    set no series; build it again on the baseline as it is now. A
    simulation calls this on its copy of the supplied system before
    anything rebuilds a series or applies its own reform;
    ``refuse_direct_writes`` finds what ``Parameter.update`` marked.
    """
    node = policy
    while True:
        baseline = node.__dict__.get("baseline")
        if baseline is None:
            return
        tree = _tree_without_detaching(node)
        baseline_tree = _tree_without_detaching(baseline)
        if tree is not None and baseline_tree is not None and tree is not baseline_tree:
            written = written_per_capita_series(
                tree, derived_per_capita_series(baseline_tree)
            )
            if written:
                raise DerivedSeriesWriteError(written)
        node = baseline


def refresh_stale_per_capita_series(policy) -> bool:
    """Rebuild a supplied system's derived series if they are out of date.

    Core builds a ``Reform`` instance (``Reform.from_dict(...)(system)``) by
    writing to a cloned tree without running any policyengine-us code, so the
    series in that tree keep the values derived before the reform. A shared
    tree is copied first, so the caller's system is never rewritten. Returns
    whether the series were rebuilt.
    """
    if not getattr(policy, "_per_capita_uprating_built", False):
        return False
    refuse_direct_writes(_tree_without_detaching(policy))
    if not stale_per_capita_series(policy.parameters):
        # A supplied system can hold inputs on a national total that no
        # ``load_variable`` hook saw (a core ``Reform`` instance's), or that
        # loaded before the tree had the total's series.
        left = _retarget_inputs_in_place(
            policy,
            total_uprated_inputs(policy.variables, _tree_without_detaching(policy)),
        )
        # It can also hold an input already pointed at a series its tree
        # lacks: core applies a ``reform=`` passed with a core ``Reform``
        # instance after this check first ran, and core's
        # ``Reform.modify_parameters`` installs a copy of the instance's
        # baseline tree.
        missing = series_read_but_missing(
            (variable.uprating for variable in policy.variables.values()),
            _tree_without_detaching(policy),
        )
        if not left and not missing:
            return False
        # One whose total has no series yet gets it on a private copy. Only
        # construction reaches here, before any branch shares this system.
    if isinstance(policy, SharedParameterPolicy):
        policy.detach_parameters()
    _own_retargeted_variables(policy)
    add_per_capita_uprating(policy)
    policy._parameters_at_instant_cache.clear()
    return True


def _supplies_system(args, kwargs) -> bool:
    """Whether a simulation's caller passed a ``tax_benefit_system`` of its own,
    by keyword or in its first positional place."""
    try:
        bound = signature(CoreSimulation.__init__).bind_partial(None, *args, **kwargs)
    except TypeError:
        # Core rejects the arguments itself; this check need not.
        return kwargs.get("tax_benefit_system") is not None
    return bound.arguments.get("tax_benefit_system") is not None


def dataset_extension_system(policy, reform, system_supplied, start_instant):
    """The system that ages a single-year dataset to the years it stores.

    It is the system the simulation runs on, with its reform, as core uses
    for every later year (issue #10789). With no reform, that is the
    simulation's own policy. With a reform and no supplied system,
    ``_prepare_spm_system`` built the policy with the reform applied. With
    both, it hands core a clone of the caller's system, and core applies the
    reform only after it loads the dataset; so age the dataset on another
    clone carrying the reform and the structural reforms its parameters turn
    on, which the simulation applies after core.
    """
    if reform is None or not system_supplied:
        return policy
    extension = clone_spm_system(policy, copy_receipts=False)
    # Core binds the simulation's own system only after it loads the data.
    # Drop any binding the caller's system carries, as
    # ``derive_reform_system`` does, so the reform reads no simulation here,
    # as while ``CountryTaxBenefitSystem(reform=...)`` builds.
    extension.__dict__.pop("simulation", None)
    if isinstance(extension, CountryTaxBenefitSystem):
        # Refuses keys, checks each member and rebuilds the series after each
        # top-level member, as the simulation's own system does.
        extension.apply_reform_set(reform)
    else:
        # A clone of a core ``Reform`` instance keeps that instance's class,
        # whose ``apply_reform_set`` is core's and checks no series, member or
        # whole, so check the reform's keys, then compare the series around
        # all of it.
        tree = _tree_without_detaching(extension)
        refuse_series_keys(tree, reform)

        def apply_on_own_tree():
            extension.apply_reform_set(reform)
            # Nor does core refuse a tree the reform put in place itself, so
            # refuse it here, before the rebuild below.
            refuse_unowned_tree(extension, tree)

        apply_refusing_series_writes(extension, None, apply_on_own_tree)
    structural = create_structural_reforms_from_parameters(
        extension.parameters, start_instant
    )
    if structural is not None:
        extension.apply_reform_set(structural)
    # A clone of a core ``Reform`` instance keeps that instance's class, whose
    # ``apply_reform_set`` is core's and rebuilds no series.
    refresh_stale_per_capita_series(extension)
    return extension


system = CountryTaxBenefitSystem()
# Every simulation without a system of its own borrows this tree
# (``share_spm_policy`` marks it then); mark it now, so code that runs before
# the first such simulation treats it as shared too.
mark_tree_shared(system.parameters)


_STATE_CODE_BACKFILL = ("state_code_str", "state_code")


def _constructor_input_sources(columns):
    """Dataset columns that supply an input through a constructor move.

    Pre-response moves always run. Social Security uses a public component
    as the reported source in the absence of its reported twin. Geography
    backfills from strings only when no state code was supplied. The base
    year keeps every supplied column, so the state code wins if present.
    """
    sources = set(PRE_RESPONSE_INPUTS)
    sources.update(
        component
        for component in SOCIAL_SECURITY_COMPONENTS
        if f"{component}_reported" not in columns
    )
    state_source, state_target = _STATE_CODE_BACKFILL
    if state_target not in columns:
        sources.add(state_source)
    return sources


@lru_cache
def _state_codes_by_fips():
    from .tools.geography.county_helpers import state_fips_by_state_code

    return {
        int(number): code
        for code, number in state_fips_by_state_code().items()
        if code in StateCode.__members__
    }


def _normalize_household_states(people, households, default_period, axes=None):
    """Resolve state inputs by household and year before Core fills missing rows."""
    from numbers import Integral

    from policyengine_core.periods import period

    if not isinstance(households, dict):
        return None
    source, target = _STATE_CODE_BACKFILL

    swept_names = set()
    swept_periods_by_index = {}
    state_periods = {}
    for dimension in axes if isinstance(axes, (list, tuple)) else ():
        if not isinstance(dimension, (list, tuple)):
            continue
        for axis in dimension:
            if not isinstance(axis, dict):
                continue
            ax_name = axis.get("name")
            if ax_name not in (target, "state_name", "state_fips"):
                continue
            raw_index = axis.get("index")
            ax_index = 0 if raw_index is None else raw_index
            if isinstance(ax_index, bool) or not isinstance(ax_index, Integral):
                return None
            ax_date = axis.get("period") or default_period
            try:
                ax_period = str(period(ax_date)) if ax_date is not None else None
                if ax_period is not None:
                    year = period(ax_period).start.year
                    if state_periods.setdefault(year, ax_period) != ax_period:
                        return None
            except (ValueError, TypeError):
                return None
            swept_names.add(ax_name)
            swept_periods_by_index.setdefault(int(ax_index), set()).add(ax_period)

    if len(swept_names) > 1:
        return None
    swept_field = next(iter(swept_names), None)

    def member_name(value, enum):
        # DC occupies different positions in StateName and StateCode.
        if isinstance(value, enum):
            return value.name
        if (
            isinstance(value, Integral)
            and not isinstance(value, bool)
            and 0 <= value < len(enum)
        ):
            return enum._member_names_[value]
        return value

    def dated_values(household, variable):
        values = household.get(variable, {})
        if not isinstance(values, dict):
            values = {default_period: values}
        # Core must find the same input array for equivalent periods.
        return {
            str(period(date)): value
            for date, value in values.items()
            if value is not None and not (variable == source and value == "")
        }

    rows = []
    code_periods = set()
    for index, (hh_name, household) in enumerate(households.items()):
        if not isinstance(household, dict):
            return None
        try:
            states = dated_values(household, source)
            states.update(dated_values(household, target))
            names = dated_values(household, "state_name")
            fips = dated_values(household, "state_fips")
            # Core builds one array across households. A monthly input and
            # a yearly input can overwrite each other, even on different rows.
            for date in states.keys() | names.keys() | fips.keys():
                year = period(date).start.year
                if state_periods.setdefault(year, date) != date:
                    return None
        except (ValueError, TypeError):
            # Leave invalid periods to Core's validation.
            return None
        swept_dates = swept_periods_by_index.get(index, set())
        if swept_dates:
            # Bail out if a swept household supplies a conflicting higher-level
            # state input on a swept period (or any period when the axis period
            # is unspecified), so we never pop higher-level inputs from fixed
            # households while leaving them on the swept household.
            higher = (
                states.keys() | names.keys()
                if swept_field == "state_fips"
                else states.keys()
                if swept_field == "state_name"
                else set()
            )
            if higher and (None in swept_dates or (higher & swept_dates)):
                return None
        code_periods.update(states)
        rows.append((index, hh_name, household, states, names, fips, swept_dates))

    if not code_periods:
        return None

    # Build updated copies atomically so caller dicts are never mutated and a
    # partial failure leaves the original situation intact.
    updated_households = {hh_name: dict(hh) for hh_name, hh in households.items()}
    by_code = None
    if swept_field == "state_fips":
        from .tools.geography.county_helpers import state_fips_by_state_code

        by_code = state_fips_by_state_code()

    # A code input disables the state_name -> state_code formula for the
    # whole period. Resolve missing rows before Core fills them with CA.
    for index, hh_name, _, states, names, fips, swept_dates in rows:
        try:
            fips = {date: int(value) for date, value in fips.items()}
        except (ValueError, TypeError, OverflowError):
            # Bail out before mutating any row so Core validates originals.
            return None
        target_dates = code_periods - swept_dates if None not in swept_dates else set()
        for date in target_dates:
            if date in states:
                names.setdefault(date, member_name(states[date], StateCode))
            elif date in names:
                states[date] = member_name(names[date], StateName)
            elif date in fips:
                code = _state_codes_by_fips().get(fips[date])
                if code is not None:
                    states[date] = names[date] = code

        updated = updated_households[hh_name]
        if swept_field == "state_fips":
            try:
                for date, name in names.items():
                    code = member_name(name, StateName)
                    if date in states:
                        fips[date] = int(by_code[code])
                    else:
                        fips.setdefault(date, int(by_code[code]))
            except KeyError:
                return None
            if fips:
                updated["state_fips"] = fips
            updated.pop("state_name", None)
            updated.pop(target, None)
        elif swept_field == "state_name":
            if names:
                updated["state_name"] = names
            updated.pop(target, None)
        else:
            if states:
                updated[target] = states
            if names:
                updated["state_name"] = names
        # Always drop state_code_str (including empty "" entries) across every
        # household once state_code/state_name/state_fips has been normalized.
        updated.pop(source, None)

    if len(updated_households) >= 2:
        # Core sizes the input arrays before adding a home for each unlisted person.
        # Include those rows now so they receive state_code's own default.
        listed = set()
        for household in updated_households.values():
            members = household.get("members", [])
            if isinstance(members, str) or (
                isinstance(members, int) and not isinstance(members, bool)
            ):
                members = [members]
            if not isinstance(members, (list, tuple)):
                return updated_households
            listed.update(map(str, members))
        for person in people:
            if str(person) not in listed:
                name = str(person)
                while name in updated_households:
                    name += "_"
                updated_households[name] = {"members": [person]}
    return updated_households


def _response_inputs(system, simulation=None):
    """Yield unused US pairs whose public variable still adds the base."""
    if not _is_us_system(system):
        return

    for public, base in PRE_RESPONSE_INPUTS.items():
        variable = system.variables.get(public)
        destination = system.variables.get(base)
        if (
            variable is None
            or destination is None
            or variable.is_neutralized
            or destination.is_neutralized
            or variable.formulas
            or base not in (variable.adds or ())
        ):
            continue
        # The constructor passes itself here while still empty. A later
        # update must respect values stored on either name on any branch.
        if simulation is not None and any(
            simulation.get_known_periods(name) for name in (public, base)
        ):
            continue
        yield public, base


def _is_migratable_period(raw_period):
    """Return whether ``raw_period`` is a single year or single month."""
    from policyengine_core.periods import MONTH, YEAR, period

    if raw_period is None:
        return False
    dated = period(raw_period)
    return dated.unit in (YEAR, MONTH) and dated.size == 1


def _amounts_before_response(entries, names, default_period, system):
    """Combine one person's amounts under Core's spelling of each period.

    ``names`` gives the public name first. For the same period its amount takes
    precedence, including zero. Leave separately stored multi-period spans or
    ETERNITY values on their original variable so Core reports errors and
    consistency checks under the caller's field name.
    """
    import numpy as np
    from policyengine_core.periods import MONTH, YEAR, period

    amounts = {}
    for name in reversed(names):
        if name not in entries:
            continue
        submitted = entries[name]
        if not isinstance(submitted, dict):
            if default_period is None:
                return None
            submitted = {default_period: submitted}
        for input_period, amount in submitted.items():
            dated = period(input_period)
            if dated.unit not in (YEAR, MONTH) or dated.size != 1:
                return None
            if amount is None:
                amounts.setdefault(str(dated), None)
                continue
            if np.isnan(system.variables[name].check_set_value(amount)).any():
                return None
            amounts[str(dated)] = amount
    return amounts


def _enter_inputs_before_response(people, axes, default_period, system):
    """Store each person's wages, hours and gains on the variables rules read.

    ``employment_income`` adds any labor supply response to
    ``employment_income_before_lsr``, and programs such as TANF read the second.
    ``Simulation`` moves such inputs once Core has built its arrays. This runs
    earlier, while each person's submitted values are known, for two reasons.
    Core fills omitted rows with zeros, so a later move erases an amount that
    someone else entered under the pre-response name. And a simulation that
    only ``SimulationBuilder`` builds, like a YAML test's, never gets the later
    move. Core then applies axes to the combined inputs.

    Commits atomically per ``(public_name, pre_response_name)`` pair across all
    people and axes without mutating caller-owned dicts.
    """
    updated_people = None
    updated_axes = None
    axes_list = axes if isinstance(axes, (list, tuple)) else None

    for public_name, pre_response_name in _response_inputs(
        system, _ENTITY_BUILD_SIMULATION.get()
    ):
        current_people = updated_people if updated_people is not None else people
        current_axes = updated_axes if updated_axes is not None else axes_list

        matching_axes = []
        if current_axes is not None:
            for dim_idx, dimension in enumerate(current_axes):
                if not isinstance(dimension, (list, tuple)):
                    continue
                for ax_idx, axis in enumerate(dimension):
                    if isinstance(axis, dict) and axis.get("name") == public_name:
                        matching_axes.append((dim_idx, ax_idx, axis))

        has_public_person = any(
            isinstance(person, dict) and public_name in person
            for person in current_people.values()
        )
        if not matching_axes and not has_public_person:
            continue

        # Validate every matching axis period before committing any change.
        can_migrate = True
        for _, _, axis in matching_axes:
            axis_period = axis.get("period")
            if axis_period is None:
                axis_period = default_period
            try:
                if not _is_migratable_period(axis_period):
                    can_migrate = False
                    break
            except (ValueError, TypeError):
                can_migrate = False
                break
        if not can_migrate:
            continue

        # Stage combined amounts for every person before mutating anything.
        staged = {}
        for pid, person in current_people.items():
            if not isinstance(person, dict):
                continue
            if public_name not in person and pre_response_name not in person:
                continue
            try:
                amounts = _amounts_before_response(
                    person,
                    (public_name, pre_response_name),
                    default_period,
                    system,
                )
            except (ValueError, TypeError):
                # Let Core report invalid dates and amounts under the original name.
                can_migrate = False
                break
            if amounts is None:
                can_migrate = False
                break
            staged[pid] = amounts
        if not can_migrate:
            continue

        if staged:
            if updated_people is None:
                updated_people = dict(people)
            for pid, amounts in staged.items():
                person_copy = {
                    k: v for k, v in updated_people[pid].items() if k != public_name
                }
                person_copy[pre_response_name] = amounts
                updated_people[pid] = person_copy

        if matching_axes:
            if updated_axes is None:
                updated_axes = [
                    list(dim) if isinstance(dim, (list, tuple)) else dim
                    for dim in axes_list
                ]
            for dim_idx, ax_idx, axis in matching_axes:
                updated_axes[dim_idx][ax_idx] = {**axis, "name": pre_response_name}

    return updated_people, updated_axes


def _enter_flat_inputs_before_response(inputs, default_period, system, simulation=None):
    """Rename fields without changing order, period keys or value objects."""
    import numpy as np
    from policyengine_core.simulations.helpers import _get_person_count

    if not isinstance(inputs, dict):
        return inputs

    existing_count = (
        simulation.persons.count
        if simulation is not None and getattr(simulation, "persons", None) is not None
        else 0
    )
    count = existing_count or _get_person_count(inputs)
    renames = {}
    for public, base in _response_inputs(system, simulation):
        if public not in inputs or base in inputs:
            continue
        value = inputs[public]
        try:
            if isinstance(value, dict):
                if not all(_is_migratable_period(p) for p in value):
                    continue
                amounts = value.values()
            elif default_period is not None:
                if not _is_migratable_period(default_period):
                    continue
                amounts = (value,)
            else:
                continue
            # Let Core diagnose invalid values under the name the caller used.
            variable = system.variables[public]
            for amount in amounts:
                array = np.atleast_1d(variable.check_set_value(amount))
                if len(array) != count or np.isnan(array).any():
                    break
            else:
                renames[public] = base
        except (ValueError, TypeError):
            continue
    if not renames:
        return inputs
    return {renames.get(name, name): value for name, value in inputs.items()}


def _move_inputs_to_pre_response_variables(simulation):
    """Store aggregate inputs on the pre-response variables they derive from."""
    for aggregate, pre_response in PRE_RESPONSE_INPUTS.items():
        holder = simulation.get_holder(aggregate)
        for known_period in holder.get_known_periods():
            array = holder.get_array(known_period)
            simulation.set_input(pre_response, known_period, array)
            holder.delete_arrays(known_period)


def _sync_input_variables(simulation):
    """List the variables that hold inputs after the moves and backfill.

    Core records ``input_variables`` before the pre-response moves and the
    ``state_code`` backfill run, so the recorded list still names the emptied
    aggregates and ``state_code_str`` and omits the variables that now hold
    their values. Branch-based variables such as ``marginal_tax_rate`` delete
    every variable outside this list, so a stale list erases those inputs in
    the branch: a wage-earning parent's TANF then counts no earnings.
    """
    moved = (
        *PRE_RESPONSE_INPUTS,
        *PRE_RESPONSE_INPUTS.values(),
        *_STATE_CODE_BACKFILL,
    )

    def holds_input(variable):
        return len(simulation.get_holder(variable).get_known_periods()) > 0

    input_variables = [
        variable
        for variable in simulation.input_variables
        if variable not in moved or holds_input(variable)
    ]
    simulation.input_variables = input_variables + [
        variable
        for variable in moved
        if variable not in input_variables and holds_input(variable)
    ]


def _rebuild_baseline_branch(simulation):
    """Branch a reformed simulation's baseline again, after the moves.

    Core branches the baseline while it constructs a reformed simulation
    (from Core 3.41.0, when migrate_social_security_inputs first reads
    ``baseline``), before the wrappers move inputs and backfill
    ``state_code``. The branch therefore kept ``employment_income`` and
    ``weekly_hours_worked`` as inputs, left ``employment_income_before_lsr`` and
    ``weekly_hours_worked_before_lsr`` empty, and kept the stale
    ``input_variables``. Its TANF counted no earnings, and the baseline
    marginal tax rate that labor supply responses compare against erased
    pre-response wages. Branching again from the simulation gives the
    baseline the same initial inputs as the reform,
    except those the reform stored for its own definition of a variable in
    another entity or with other ``ETERNITY`` storage, which core's branch
    dropped too. Where it would drop such an input, it raises instead,
    naming the variable (``_refuse_inputs_baseline_policy_drops``).

    A simulation built from a situation marked as a dataset's
    (``holds_dataset_inputs`` without ``is_over_dataset``) that holds an arm
    raises ``ValueError`` here, before anything changes.
    PolicyEngine/policyengine-us#11284 tracks that case.
    """
    if (
        simulation.branches.get("baseline") is not None
        and holds_dataset_inputs(simulation)
        and not simulation.is_over_dataset
    ):
        raise ValueError(
            "A simulation built from a situation marked `_dataset_inputs: true`, "
            "such as a snapshot or extracted situation of a dataset simulation, "
            "does not yet take reform=. Build the dataset simulation with "
            "reform=, or build this one without it. "
            "See PolicyEngine/policyengine-us#11284."
        )
    baseline = simulation.branches.pop("baseline", None)
    if baseline is None:
        return
    # A branch copies its parent's attributes, and a baseline whose own
    # baseline is set would compute behavioral responses.
    simulation.baseline = None
    rebuilt = simulation.get_branch("baseline")
    rebuilt.trace = simulation.trace
    rebuilt.tracer = simulation.tracer
    rebuilt.tax_benefit_system = baseline.tax_benefit_system
    # Cloning bound holders to reform variables. Restoring policy must also
    # drop holders whose entity or storage the baseline's variables cannot
    # use, restore the other bindings and remove inputs that exist only in
    # the reform. A kept holder would hand the baseline the reform's input:
    # under a reform that stores ``child_care_subsidies`` for all time, the
    # baseline read that input in place of its own formula. A dropped holder
    # takes its inputs with it, and the baseline would calculate one the
    # caller gave, so it refuses such an input first.
    rebuilt._refuse_inputs_baseline_policy_drops()
    rebuilt._rebind_holders()
    # As core's own baseline, this one runs under another system than the
    # simulation whose list of input variables it copied, so it keeps its own.
    rebuilt.input_variables = list(rebuilt.input_variables)
    rebuilt._isolate_parameter_tracing()
    simulation.baseline = rebuilt
    # The rebuilt arm keeps that branch's policy and so its SPM provider.
    # Before Core 3.41.0, Core's ``__init__`` built the branch, and the SPM
    # mixin then told its provider which counties were not supplied as text.
    # From 3.41.0 Core builds it only when something first reads ``baseline``
    # (here, migrate_social_security_inputs), after the mixin has recorded
    # them, so the arm accepted a mistyped county the reform arm rejects.
    rebuilt._record_county_input_types()


def _backfill_state_code_from_str(simulation):
    """Backfill the ``state_code`` enum from a ``state_code_str`` input.

    The geography variables derive one-directionally
    (``state_fips`` -> ``state_name`` -> ``state_code`` -> ``state_code_str``),
    so a situation that sets only ``state_code_str`` feeds no upstream reader:
    every variable that reads the ``state_code`` enum silently falls back to
    its default (``StateCode.CA``) while ``state_code_str`` readers see the
    intended state (PolicyEngine/policyengine-us#8887).

    Mirror the ``employment_income`` -> ``employment_income_before_lsr`` moves
    above: when ``state_code`` has no known periods but ``state_code_str``
    does, encode the strings into ``state_code`` and drop the
    ``state_code_str`` arrays so derivation is canonical (``state_code_str``
    re-derives from ``state_code``). An explicitly set ``state_code`` always
    wins. The same backfill runs for dataset and situation inputs.
    """
    source, target = _STATE_CODE_BACKFILL
    state_code = simulation.get_holder(target)
    if state_code.get_known_periods():
        # An explicit state_code (e.g. from a dataset or situation) wins.
        return
    state_code_str = simulation.get_holder(source)
    for known_period in state_code_str.get_known_periods():
        array = state_code_str.get_array(known_period)
        simulation.set_input(target, known_period, StateCode.encode(array))
        state_code_str.delete_arrays(known_period)


def _mark_ltss_explicit_marital_separation_inputs(situation, default_period=None):
    """Mark persons/periods where sparse LTSS inputs (marital_separation,
    monthly_age) were explicitly provided.

    Without explicit-input markers, passing
    ``medicaid_ltss_is_month_of_marital_separation=False`` for one couple pads
    other couples with ``False``, and passing ``monthly_age`` for one person
    pads omitted adults with ``0`` while explicit ``monthly_age=0`` infants
    must not be overwritten by annual ``age``'s default of ``40``.
    """
    if not isinstance(situation, dict):
        return situation
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation
    sparse_pairs = (
        (
            "medicaid_ltss_is_month_of_marital_separation",
            "medicaid_ltss_marital_separation_explicit_marker",
        ),
        (
            "monthly_age",
            "medicaid_ltss_monthly_age_explicit_marker",
        ),
    )
    axes = situation.get("axes")
    active_pairs = []
    for src_var, marker_var in sparse_pairs:
        has_axis = isinstance(axes, (list, tuple)) and any(
            isinstance(ax, dict) and ax.get("name") == src_var
            for dim in axes
            if isinstance(dim, (list, tuple))
            for ax in dim
        )
        has_input = any(
            isinstance(person_data, dict) and src_var in person_data
            for person_data in people.values()
        )
        if has_axis or has_input:
            active_pairs.append((src_var, marker_var, has_axis))
    if not active_pairs:
        return situation
    situation = deepcopy(situation)
    person_keys = list(situation["people"].keys())
    for src_var, marker_var, has_axis in active_pairs:
        for person_data in situation["people"].values():
            if not isinstance(person_data, dict) or src_var not in person_data:
                continue
            raw_val = person_data[src_var]
            if raw_val is None:
                continue
            if isinstance(raw_val, dict):
                non_null_keys = [k for k, v in raw_val.items() if v is not None]
                if not non_null_keys:
                    continue
                marker_map = person_data.get(marker_var)
                if not isinstance(marker_map, dict):
                    marker_map = {}
                    person_data[marker_var] = marker_map
                for pkey in non_null_keys:
                    marker_map[pkey] = True
            elif default_period is not None:
                person_data[marker_var] = {str(default_period): True}
            else:
                person_data[marker_var] = True
        if has_axis:
            import numbers

            for dim in situation["axes"]:
                if not isinstance(dim, (list, tuple)):
                    continue
                for ax in dim:
                    if not isinstance(ax, dict) or ax.get("name") != src_var:
                        continue
                    ax_idx = ax.get("index", 0)
                    if ax_idx is None:
                        ax_idx = 0
                    ax_p = ax.get("period") or default_period
                    if (
                        isinstance(ax_idx, numbers.Integral)
                        and not isinstance(ax_idx, bool)
                        and 0 <= int(ax_idx) < len(person_keys)
                    ):
                        p_data = situation["people"][person_keys[int(ax_idx)]]
                        if isinstance(p_data, dict):
                            if ax_p is not None:
                                marker_map = p_data.get(marker_var)
                                if not isinstance(marker_map, dict):
                                    marker_map = {}
                                    p_data[marker_var] = marker_map
                                marker_map[str(ax_p)] = True
                            else:
                                p_data[marker_var] = True
    return situation


_LTSS_SEP_INVALIDATION_VARS = (
    "medicaid_ltss_va_aid_and_attendance_income",
    "medicaid_ltss_excluded_impairment_related_work_expenses",
    "medicaid_ltss_gross_earned_income",
    "medicaid_ltss_gross_unearned_income",
    "medicaid_ltss_qit_adjusted_earned_income",
    "medicaid_ltss_qit_adjusted_unearned_income",
    "medicaid_ltss_qit_adjusted_needs_based_income",
    "medicaid_ltss_qit_adjusted_income",
    "ia_medicaid_ltss_mait_invalid",
    "ok_medicaid_ltss_income_trust_invalid",
    "co_medicaid_ltss_income_trust_invalid",
    "or_medicaid_ltss_income_trust_invalid",
    "medicaid_ltss_special_income_limit",
    "medicaid_ltss_financial_pathway",
    "medicaid_ltss_assistance_unit_size",
    "medicaid_ltss_individual_countable_income",
    "medicaid_ltss_couple_countable_income",
    "medicaid_ltss_countable_income",
    "is_medicaid_ltss_income_eligible",
    "medicaid_ltss_countable_resources",
    "medicaid_ltss_community_spouse_countable_resources",
    "medicaid_ltss_csra",
    "medicaid_ltss_csra_resource_eligible",
    "medicaid_ltss_home_equity_eligible",
    "medicaid_ltss_mmmna",
    "is_medicaid_ltss_financial_threshold_eligible",
)

from contextvars import ContextVar as _LtssContextVar

_IN_LTSS_INVALIDATION = _LtssContextVar("_in_ltss_invalidation", default=False)


def _invalidate_ltss_sep_dependents(simulation, period=None, exclude_var=None):
    if _IN_LTSS_INVALIDATION.get():
        return
    inv_tok = _IN_LTSS_INVALIDATION.set(True)
    try:
        from policyengine_core import periods as pe_periods

        period_obj = None
        if period is not None:
            try:
                period_obj = pe_periods.period(period)
            except Exception:
                period_obj = period
        branch_name = getattr(simulation, "branch_name", "default")
        get_vis = getattr(simulation, "_get_visible_branch_names", None)
        visible_branches = list(get_vis()) if callable(get_vis) else [branch_name]
        _fast_cache = getattr(simulation, "_fast_cache", None)
        # Clear carried-over and spanning non-input arrays (including annual
        # aggregates and earlier same-year months reading the annual aggregate)
        # on exclude_var itself (e.g., deleting July LTCI or resources). For
        # lifetime (ETERNITY) inputs (e.g., disability before age 65), clear
        # every cached year regardless of the dated mutation period.
        excl_var_obj = (
            simulation.tax_benefit_system.variables.get(exclude_var)
            if exclude_var is not None
            else None
        )
        if (
            period_obj is None
            or getattr(excl_var_obj, "definition_period", None) == pe_periods.ETERNITY
            or getattr(period_obj, "unit", None) == pe_periods.ETERNITY
        ):
            cutoff_start = None
        else:
            cutoff_start = period_obj.this_year.start

        # O(1) fast path for non-LTSS households: if this simulation explicitly
        # recorded false for both LTSS flags (fresh simulations initialize both
        # to False; legacy pickled simulations without these attributes fall
        # through to scan existing holders), skip holder scanning completely.
        if (
            hasattr(simulation, "_ltss_ever_computed")
            and hasattr(simulation, "_ltss_has_any_input")
            and not (simulation._ltss_ever_computed or simulation._ltss_has_any_input)
        ):
            return

        # Only inspect already-instantiated LTSS holders on this simulation
        # (never scan all 8,000+ tax_benefit_system.variables when no LTSS
        # holder has been touched — keeps non-LTSS counterfactuals O(1)).
        ltss_holders = []
        for pop in getattr(simulation, "populations", {}).values():
            holders_map = getattr(pop, "_holders", None)
            if not isinstance(holders_map, dict):
                continue
            for v_name, h_obj in list(holders_map.items()):
                if (
                    "medicaid_ltss" in v_name
                    and v_name != exclude_var
                    and not v_name.endswith("_explicit_marker")
                ):
                    ltss_holders.append((v_name, h_obj))
        has_any_ltss_holder = bool(ltss_holders)
        if not has_any_ltss_holder and (
            exclude_var is None
            or all(
                exclude_var not in (getattr(p, "_holders", None) or {})
                for p in getattr(simulation, "populations", {}).values()
            )
        ):
            return

        def _is_recorded_user_input(h_obj, inp_p, vis_b, storage_name=None):
            var_name = h_obj.variable.name
            sp_fn = getattr(h_obj, "_storage_period", None)
            st_p = sp_fn(inp_p) if callable(sp_fn) else inp_p
            # Use ONLY this simulation/branch's own replay snapshot (copied at
            # get_branch time) so post-branch writes on a live parent never
            # promote a child's older raw disk cache into a replayable input.
            uik = getattr(simulation, "_user_input_keys", None)
            if uik is None or (
                (var_name, vis_b, st_p) not in uik
                and (var_name, vis_b, inp_p) not in uik
            ):
                return False
            stores_ui = getattr(h_obj, "_stores_user_input", None)
            if callable(stores_ui):
                return bool(stores_ui(inp_p, vis_b, storage_name=storage_name))
            return True

        def _is_shadowing_ancestor_disk_input(h_obj, inp_p, vis_b):
            mem = getattr(h_obj, "_memory_storage", None)
            disk = getattr(h_obj, "_disk_storage", None)
            if mem is None and disk is None:
                return False
            if _is_recorded_user_input(
                h_obj, inp_p, vis_b, storage_name="memory"
            ) or _is_recorded_user_input(h_obj, inp_p, vis_b, storage_name="disk"):
                return False
            has_raw_here = any(
                st is not None
                and st.has(inp_p, vis_b)
                and not st.is_derived(inp_p, vis_b)
                for st in (mem, disk)
            )
            if not has_raw_here:
                return False
            try:
                start_i = visible_branches.index(vis_b) + 1
            except ValueError:
                start_i = 0
            return any(
                _is_recorded_user_input(h_obj, inp_p, anc_b, storage_name="disk")
                or _is_recorded_user_input(h_obj, inp_p, anc_b, storage_name="memory")
                for anc_b in visible_branches[start_i:]
            )

        def _get_saved_slot(h_obj, inp_p, vis_b):
            """Return (arr, is_user_input) preferring genuine user inputs over raw caches."""
            if _is_shadowing_ancestor_disk_input(h_obj, inp_p, vis_b):
                return None, False
            get_stored = getattr(h_obj, "get_stored_input", None)
            if _is_recorded_user_input(h_obj, inp_p, vis_b):
                if callable(get_stored):
                    val = get_stored(inp_p, vis_b)
                    if val is not None:
                        return val, True
                for loc, st_obj in (
                    ("memory", getattr(h_obj, "_memory_storage", None)),
                    ("disk", getattr(h_obj, "_disk_storage", None)),
                ):
                    if st_obj is not None and _is_recorded_user_input(
                        h_obj, inp_p, vis_b, storage_name=loc
                    ):
                        val = st_obj.get(inp_p, vis_b)
                        if val is not None:
                            return val, True
            for st_obj in (
                getattr(h_obj, "_memory_storage", None),
                getattr(h_obj, "_disk_storage", None),
            ):
                if (
                    st_obj is not None
                    and st_obj.has(inp_p, vis_b)
                    and not st_obj.is_derived(inp_p, vis_b)
                ):
                    val = st_obj.get(inp_p, vis_b)
                    if val is not None:
                        return val, False
            return None, False

        def _get_all_stored_input_periods(h_obj, vis_b):
            periods = set(h_obj.get_input_periods(branch_name=vis_b))
            for loc, st_obj in (
                ("memory", getattr(h_obj, "_memory_storage", None)),
                ("disk", getattr(h_obj, "_disk_storage", None)),
            ):
                if st_obj is None:
                    continue
                known_bp = getattr(st_obj, "get_known_branch_periods", None)
                if callable(known_bp):
                    cand_ps = [p_s for sb, p_s in known_bp() if sb == vis_b]
                else:
                    cand_ps = list(st_obj.get_known_periods(vis_b))
                for p_s in cand_ps:
                    if p_s in periods:
                        continue
                    if _is_recorded_user_input(h_obj, p_s, vis_b, storage_name=loc):
                        periods.add(p_s)
                    elif st_obj.has(p_s, vis_b) and not st_obj.is_derived(p_s, vis_b):
                        periods.add(p_s)
            return periods

        def _has_shadowing_memory_cache(h_obj, inp_p, vis_b):
            if _is_shadowing_ancestor_disk_input(h_obj, inp_p, vis_b):
                return True
            mem = getattr(h_obj, "_memory_storage", None)
            disk = getattr(h_obj, "_disk_storage", None)
            if mem is None or disk is None:
                return False
            return (
                mem.has(inp_p, vis_b)
                and not mem.is_derived(inp_p, vis_b)
                and not _is_recorded_user_input(
                    h_obj, inp_p, vis_b, storage_name="memory"
                )
                and _is_recorded_user_input(h_obj, inp_p, vis_b, storage_name="disk")
            )

        def _restore_saved_slots(h_obj, saved_slots, vis_b):
            for inp_p, (arr_c, is_ui) in saved_slots.items():
                if is_ui:
                    h_obj.set_input(inp_p, arr_c, branch_name=vis_b)
                else:
                    h_obj.put_in_cache(arr_c, inp_p, branch_name=vis_b, derived=False)

        if (
            exclude_var is not None
            and period_obj is not None
            and exclude_var in simulation.tax_benefit_system.variables
        ):
            self_h = simulation.get_holder(exclude_var)
            if self_h is not None:
                self_inputs = set(self_h.get_input_periods(branch_name=branch_name))
                if isinstance(_fast_cache, dict):
                    for k in [
                        ck
                        for ck in list(_fast_cache.keys())
                        if isinstance(ck, tuple)
                        and len(ck) >= 2
                        and ck[0] == exclude_var
                        and ck[1] not in self_inputs
                        and (cutoff_start is None or ck[1].stop >= cutoff_start)
                    ]:
                        _fast_cache.pop(k, None)
                for vis_branch in visible_branches:
                    vis_self_in = set(self_h.get_input_periods(branch_name=vis_branch))
                    all_self_in = _get_all_stored_input_periods(self_h, vis_branch)
                    self_to_del = [
                        p_k
                        for p_k in list(
                            self_h.get_known_periods(branch_name=vis_branch)
                        )
                        if (
                            p_k not in vis_self_in
                            or _has_shadowing_memory_cache(self_h, p_k, vis_branch)
                        )
                        and (cutoff_start is None or p_k.stop >= cutoff_start)
                    ]
                    if not self_to_del:
                        continue
                    saved_self_in = {}
                    for inp_p in all_self_in:
                        if any(
                            inp_p.start <= td.stop and td.start <= inp_p.stop
                            for td in self_to_del
                        ):
                            arr_c, is_ui = _get_saved_slot(self_h, inp_p, vis_branch)
                            if arr_c is not None:
                                saved_self_in[inp_p] = (arr_c.copy(), is_ui)
                    for kp in self_to_del:
                        self_h.delete_arrays(kp, branch_name=vis_branch)
                    _restore_saved_slots(self_h, saved_self_in, vis_branch)
        if not ltss_holders:
            return
        for dep_var, holder in ltss_holders:
            if holder is None:
                continue
            input_periods = set(holder.get_input_periods(branch_name=branch_name))
            if isinstance(_fast_cache, dict):
                for k in [
                    ck
                    for ck in list(_fast_cache.keys())
                    if isinstance(ck, tuple)
                    and len(ck) >= 2
                    and ck[0] == dep_var
                    and ck[1] not in input_periods
                    and (cutoff_start is None or ck[1].stop >= cutoff_start)
                ]:
                    _fast_cache.pop(k, None)
            for vis_branch in visible_branches:
                vis_inputs = set(holder.get_input_periods(branch_name=vis_branch))
                all_vis_inputs = _get_all_stored_input_periods(holder, vis_branch)
                to_delete = [
                    kp
                    for kp in list(holder.get_known_periods(branch_name=vis_branch))
                    if (
                        kp not in vis_inputs
                        or _has_shadowing_memory_cache(holder, kp, vis_branch)
                    )
                    and (cutoff_start is None or kp.stop >= cutoff_start)
                ]
                if not to_delete:
                    continue
                saved_inputs = {}
                for inp_p in all_vis_inputs:
                    if any(
                        inp_p.start <= td.stop and td.start <= inp_p.stop
                        for td in to_delete
                    ):
                        arr, is_ui = _get_saved_slot(holder, inp_p, vis_branch)
                        if arr is not None:
                            saved_inputs[inp_p] = (arr.copy(), is_ui)
                for td in to_delete:
                    holder.delete_arrays(td, branch_name=vis_branch)
                _restore_saved_slots(holder, saved_inputs, vis_branch)
    finally:
        _IN_LTSS_INVALIDATION.reset(inv_tok)


_LTSS_EXPLICIT_MARKER_MAP = {
    "medicaid_ltss_is_month_of_marital_separation": (
        "medicaid_ltss_marital_separation_explicit_marker"
    ),
    "monthly_age": "medicaid_ltss_monthly_age_explicit_marker",
}


def _sync_ltss_marital_separation_set_input(
    simulation, variable_name, period, value, raw_set_input=None
):
    if _IN_LTSS_INVALIDATION.get():
        return
    if (
        isinstance(variable_name, str)
        and "medicaid_ltss" in variable_name
        and not variable_name.endswith("_explicit_marker")
    ):
        simulation._ltss_has_any_input = True
    marker_var = (
        _LTSS_EXPLICIT_MARKER_MAP.get(variable_name)
        if isinstance(variable_name, str)
        else None
    )
    if marker_var is not None:
        import numpy as np

        arr = np.asarray(value)
        marker_val = np.ones(arr.shape, dtype=bool) if arr.ndim > 0 else True
        if marker_var in simulation.tax_benefit_system.variables:
            mk_tok = _IN_LTSS_INVALIDATION.set(True)
            try:
                simulation.set_input(marker_var, period, marker_val)
            finally:
                _IN_LTSS_INVALIDATION.reset(mk_tok)
            input_variables = getattr(simulation, "input_variables", None)
            if input_variables is not None:
                added = [
                    vn
                    for vn in (variable_name, marker_var)
                    if vn not in input_variables
                ]
                if added:
                    simulation.input_variables = [*input_variables, *added]
        fc = getattr(simulation, "_fast_cache", None)
        if isinstance(fc, dict):
            for ck in [
                k
                for k in list(fc.keys())
                if isinstance(k, tuple)
                and len(k) >= 2
                and k[0] in (variable_name, marker_var)
            ]:
                fc.pop(ck, None)
        _invalidate_ltss_sep_dependents(simulation, period, exclude_var=variable_name)
    elif isinstance(variable_name, str) and "medicaid_ltss" in variable_name:
        _invalidate_ltss_sep_dependents(simulation, period, exclude_var=variable_name)


def _sync_ltss_marital_separation_delete_arrays(simulation, variable_name, period=None):
    if not isinstance(variable_name, str):
        return
    marker_var = _LTSS_EXPLICIT_MARKER_MAP.get(variable_name)
    if marker_var is None and "medicaid_ltss" not in variable_name:
        return
    from policyengine_core import periods as pe_periods

    if marker_var is not None:
        if marker_var in simulation.tax_benefit_system.variables:
            marker_holder = simulation.get_holder(marker_var)
            if marker_holder is not None:
                get_vis = getattr(simulation, "_get_visible_branch_names", None)
                vis_branches = (
                    list(get_vis())
                    if callable(get_vis)
                    else [getattr(simulation, "branch_name", "default")]
                )
                if period is None:
                    for vis_b in vis_branches:
                        marker_holder.delete_arrays(branch_name=vis_b)
                else:
                    try:
                        p_obj = pe_periods.period(period)
                    except Exception:
                        p_obj = period
                    for vis_b in vis_branches:
                        marker_holder.delete_arrays(p_obj, branch_name=vis_b)
            _fast_cache = getattr(simulation, "_fast_cache", None)
            if isinstance(_fast_cache, dict):
                p_obj = None
                if period is not None:
                    try:
                        p_obj = pe_periods.period(period)
                    except Exception:
                        p_obj = period
                for k in [
                    ck
                    for ck in list(_fast_cache.keys())
                    if isinstance(ck, tuple)
                    and len(ck) >= 2
                    and ck[0] in (variable_name, marker_var)
                    and (
                        p_obj is None
                        or (ck[1].start <= p_obj.stop and p_obj.start <= ck[1].stop)
                    )
                ]:
                    _fast_cache.pop(k, None)
    else:
        _fast_cache = getattr(simulation, "_fast_cache", None)
        if isinstance(_fast_cache, dict):
            p_obj = None
            if period is not None:
                try:
                    p_obj = pe_periods.period(period)
                except Exception:
                    p_obj = period
            for k in [
                ck
                for ck in list(_fast_cache.keys())
                if isinstance(ck, tuple)
                and len(ck) >= 2
                and ck[0] == variable_name
                and (
                    p_obj is None
                    or (ck[1].start <= p_obj.stop and p_obj.start <= ck[1].stop)
                )
            ]:
                _fast_cache.pop(k, None)
    _invalidate_ltss_sep_dependents(simulation, period, exclude_var=variable_name)


def _check_calculated_uprating(policy, variable_name):
    """Raise if ``variable_name`` uprates by a scoring-only series.

    Reads the tree without the copy-on-write barrier, so it clones nothing.
    Core sets ``uprating`` as a string; anything else is left to core.
    """
    uprating = getattr(policy.variables.get(variable_name), "uprating", None)
    if isinstance(uprating, str) and uprating:
        check_no_scoring_only_uprating(
            _tree_without_detaching(policy),
            {f"Variable {variable_name}": uprating},
        )


def _check_ltci_uprating_before_writing(simulation, variable_name):
    """Raise before ``set_input`` writes long-term care insurance income if
    the variable uprates by a scoring-only series. The sync after the write
    uprates later months by that path outside ``_calculate``, in a handler
    that swallows every error, so the check runs first, leaving the input as
    it was."""
    if variable_name == "medicaid_ltss_long_term_care_insurance_income":
        _check_calculated_uprating(simulation.tax_benefit_system, variable_name)


class ScoringOnlyUpratingCheck:
    """Check a variable's ``uprating`` each time core's ``_calculate`` runs
    for it.

    Core reads ``uprating`` only in ``_calculate``, so this check holds
    whatever registered the variable or set its ``uprating``. Registration
    through ``CountryTaxBenefitSystem.load_variable`` is checked already, but
    a core ``Reform`` instance, such as the one ``apply_reform`` returns for a
    reform's import path, registers variables through core's own loader, and
    a simulation accepts that system. The check runs as ``_calculate``
    starts, so a holder or macro-cache read inside it is checked; a result
    core's fast cache already holds is returned by ``calculate`` before
    ``_calculate`` runs, unchecked, as for any change to a variable after
    calculation.
    Core's own simulation classes get the same check from
    ``_install_scoring_only_uprating_check``.
    """

    def _calculate(self, variable_name, *args, **kwargs):
        _check_calculated_uprating(self.tax_benefit_system, variable_name)
        return super()._calculate(variable_name, *args, **kwargs)


def _primes_tracing(simulation, policy, tree_before, error) -> bool:
    """Whether a traced simulation should prime the tree a failed reform
    left on ``policy`` in place of ``tree_before``.

    Only a new tree needs a traced root of its own, and priming writes the
    tracer onto the root of a tree ``policy`` holds alone
    (``isolate_parameter_tracing``). So a new tree is primed only if
    ``policy`` put it in place itself (``holds_own_tree``) or it is marked
    shared, which priming copies first; a tree the reform put there may be
    another system's, and is left alone. Wait for the outermost reform's
    ownership check. Skip priming on a foreign-tree refusal so the tracing
    lookup cannot replace it.
    """
    if (
        not getattr(simulation, "trace", False)
        or isinstance(error, ForeignParameterTreeError)
        or _open_series_checks(policy)
    ):
        return False
    tree = _tree_without_detaching(policy)
    return tree is not tree_before and (
        holds_own_tree(policy, tree) or tree_is_shared(tree)
    )


class PerCapitaReformMixin:
    """Check and rebuild the derived per-capita series around each reform a
    simulation applies.

    A simulation's bases list it after ``SPMSimulationMixin``, so it runs
    inside the window in which a reform reaches a shared tree only through a
    private copy, and before ``SPMSimulationMixin`` hands that copy to the
    branches sharing the tree (``_adopt_detached_parameters``): a refused
    reform reaches no branch's tree. Its changes to variables reach every
    simulation sharing the variable registry, as any reform's do. Core applies each member of a tuple through
    ``apply_reform`` again, so each member is checked, and the series rebuilt,
    as it applies.

    Core binds the holders to the system and clears cached results only after
    a reform's ``apply`` returns, and ``SPMSimulationMixin`` primes a traced
    simulation's new parameter root and rebinds the holders after that. A
    reform that fails once it has begun, refused or for another reason, skips
    some or all of these, though it keeps what it applied
    (``apply_refusing_series_writes``). So it is followed by the same steps,
    and the simulation calculates under the policy it keeps rather than
    return results computed before the reform. That is no reason to keep
    using it, and a simulation refused for a tree its system did not build
    (``ForeignParameterTreeError``) still holds that tree: discard it. A
    reform that put such a tree in place and then failed for its own reason
    is refused for it too, with its own error as the cause, whether or not
    the system's series are built.
    """

    def apply_reform(self, reform):
        # Core refuses a read-only simulation before it changes anything;
        # refuse it before the failure steps below could change it.
        refuse_on_read_only(self, "apply_reform")
        policy = self.tax_benefit_system
        tree = _tree_without_detaching(policy)
        if isinstance(reform, tuple):
            # Refuse a reform dictionary in any member by key before any
            # member applies. Core then applies each member through this
            # method, which checks it and rebuilds the series after it, so a
            # later member reads the series an earlier one moved.
            refuse_series_keys(tree, reform)
            try:
                return super().apply_reform(reform)
            except Exception as error:
                # A failed member primes tracing only for a tree it put in
                # place itself; an earlier member can have put one there.
                isolate_tracing = getattr(self, "_isolate_parameter_tracing", None)
                if isolate_tracing is not None and _primes_tracing(
                    self, policy, tree, error
                ):
                    isolate_tracing()
                raise
        # Called from inside another reform's ``apply``: leave the series to
        # whatever applies that reform, as ``apply_reform_set`` does.
        within_reform = _open_series_checks(policy) > 0
        apply = super().apply_reform
        applied = []

        def apply_once():
            applied.append(True)
            result = apply(reform)
            # A tree the reform put in place itself may be another system's:
            # refuse it before any series is rebuilt on it, inside the check
            # so the failure steps below run.
            refuse_unowned_tree(policy, tree)
            return result

        try:
            apply_refusing_series_writes(policy, reform, apply_once)
        except Exception as error:
            if applied:
                self._bind_to_tax_benefit_system()
                self._invalidate_all_caches()
                try:
                    if not within_reform and not getattr(
                        policy, "_per_capita_uprating_built", False
                    ):
                        # The failure refresh checks ownership on a built
                        # policy. Check other policies before tracing can
                        # read a marked tree and detach its own copy.
                        refuse_tree_after_failure(
                            error, refuse_unowned_tree, policy, tree
                        )
                    isolate_tracing = getattr(self, "_isolate_parameter_tracing", None)
                    if isolate_tracing is not None and _primes_tracing(
                        self, policy, tree, error
                    ):
                        isolate_tracing()
                finally:
                    rebind_holders = getattr(self, "_rebind_holders", None)
                    if rebind_holders is not None:
                        rebind_holders()
            raise
        if not within_reform:
            # Core calls the reform's ``apply`` on this simulation's system
            # directly, so a dict reform never reaches ``modify_parameters``.
            refresh_per_capita_series_after_reform(policy, tree)


def _series_before_core_replay(policy, reform, system_supplied):
    """The tree of a supplied system, and a copy of its series, before core's
    ``Simulation`` applies ``reform`` to it, if that system's
    ``apply_reform_set`` is core's (a core ``Reform`` instance) and so checks
    nothing; else None.

    A reform dictionary anywhere in ``reform`` that names a derived series is
    refused here, before any of ``reform`` applies. ``policy`` is the copy
    ``_prepare_spm_system`` made of the caller's system, so the refusal
    changes nothing the caller holds."""
    if (
        not system_supplied
        or reform is None
        or isinstance(policy, CountryTaxBenefitSystem)
    ):
        return None
    tree = _tree_without_detaching(policy)
    refuse_series_keys(tree, reform)
    return tree, per_capita_series_state(tree)


def _refuse_series_written_in_core_replay(policy, before) -> None:
    """Raise if core's application of a reform to a supplied core ``Reform``
    instance wrote a derived series (``_series_before_core_replay``). A tree
    the reform put in place itself is refused as it applies
    (``SharedParameterPolicy.apply_reform_set``)."""
    if before is None:
        return
    tree, state = before
    written = _written_series(policy, tree, state)
    if written:
        raise DerivedSeriesWriteError(written)


class Simulation(
    ScoringOnlyUpratingCheck,
    TobCalculationMixin,
    SPMSimulationMixin,
    PerCapitaReformMixin,
    CoreSimulation,
):
    """
    A simulation of the tax-benefit system for the United States,
    defined against the base simulation class in the -core package.

    This simulation is commonly used for household-level impacts, as it
    does not include society-wide microdata.

    Args:
        start_instant(str: ISO date format YYYY-MM-DD): Optional; The first
        date checked when deciding which structural reforms apply; defaults
        to 2024-01-01. Most structural reforms are checked on January 1 of
        ten consecutive years from this date, and some only on this date, so
        set it when a reform's parameter turns on outside those dates.
    """

    default_tax_benefit_system = CountryTaxBenefitSystem
    default_tax_benefit_system_instance = system
    default_role = "member"
    default_calculation_period = CURRENT_YEAR
    default_input_period = CURRENT_YEAR

    def __init__(self, *args, **kwargs):
        self._ltss_ever_computed = False
        self._ltss_has_any_input = False
        start_instant: Annotated[str, "ISO date format YYYY-MM-DD"] = kwargs.pop(
            "start_instant", DEFAULT_START_DATE
        )
        spm = kwargs.pop("spm", None)
        system_supplied = _supplies_system(args, kwargs)
        args, kwargs = self._prepare_spm_system(args, kwargs, spm, start_instant)
        if system_supplied:
            refuse_supplied_instance_writes(kwargs["tax_benefit_system"])
        validate_section_911_batch_inputs(
            kwargs.get("situation"),
            kwargs.get("default_input_period") or self.default_input_period,
        )
        if system_supplied and kwargs.get("reform") is not None:
            # Core applies the reform to this copy of the caller's system
            # below, and the reform may read a per-capita series, so rebuild
            # any stale series first, as ``Microsimulation`` does. Core builds
            # a ``Reform`` instance without updating them.
            refresh_stale_per_capita_series(kwargs["tax_benefit_system"])
        replay_before = _series_before_core_replay(
            kwargs["tax_benefit_system"], kwargs.get("reform"), system_supplied
        )
        super().__init__(*args, **kwargs)
        _refuse_series_written_in_core_replay(self.tax_benefit_system, replay_before)

        reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters, start_instant
        )
        if reform is not None:
            self.apply_reform(reform)
        if system_supplied:
            # A supplied core ``Reform`` instance was built, and has any reform
            # passed with it applied, by core code that rebuilds no series, so
            # check them here: years with no stored input uprate on them.
            refresh_stale_per_capita_series(self.tax_benefit_system)

        migrate_social_security_inputs(self)
        _move_inputs_to_pre_response_variables(self)
        # Geography backfill: state_code_str-only input -> state_code enum.
        _backfill_state_code_from_str(self)
        _sync_input_variables(self)
        _rebuild_baseline_branch(self)
        _fill_ltci_reformed_missing_rows(self, super().set_input)
        self._ltss_init_done = True

    def set_input(self, variable_name, period, value):
        if _is_ignored_ltss_set_input(self, variable_name, period):
            super().set_input(variable_name, period, value)
            return
        _check_ltci_uprating_before_writing(self, variable_name)
        _ny_prov_vars = (
            "spouse_separate_adjusted_gross_income",
            "spouse_separate_tax_unit_size",
            "ny_tax_unit_is_required_to_file",
        )
        _ny_sim_was_recorded = True
        if (
            variable_name in _ny_prov_vars
            and period is not None
            and (
                getattr(self, "_ltss_init_done", False)
                or getattr(self, "parent_branch", None) is not None
            )
        ):
            try:
                from policyengine_core import periods as _pe_ny_s

                _h_ny_s = self.get_holder(variable_name)
                if _h_ny_s is not None and not getattr(
                    _h_ny_s.variable, "is_neutralized", False
                ):
                    _p_ny_s = _pe_ny_s.period(period)
                    _rec_ny_s = getattr(_h_ny_s, "_ltss_set_inputs", None) or ()
                    _ny_sim_was_recorded = (self.branch_name, _p_ny_s) in _rec_ny_s
            except Exception:
                pass
        _is_noop_s = _is_noop_ltss_sim_set_input(self, variable_name, period, value)
        if not _ltci_set_input_per_person(
            self, super().set_input, variable_name, period, value
        ):
            super().set_input(variable_name, period, value)
        if _is_noop_s:
            return
        if getattr(self, "_ltss_init_done", False) or (
            getattr(self, "parent_branch", None) is not None
        ):
            from policyengine_core import periods as pe_periods

            try:
                holder = self.get_holder(variable_name)
                if holder is not None:
                    rec = getattr(holder, "_ltss_set_inputs", None)
                    holder._ltss_set_inputs = (
                        frozenset(rec) if rec is not None else frozenset()
                    ) | {(self.branch_name, pe_periods.period(period))}
            except Exception:
                pass
            if not _ny_sim_was_recorded:
                try:
                    self.drop_computed_arrays()
                except Exception:
                    pass
        _sync_ltss_set_input(self, super().set_input, variable_name, period, value)
        _after_ltss_set_input(self, super().set_input, variable_name, period)


def _is_noop_ltss_sim_set_input(simulation, variable_name, period, value):
    """Return True when writing ``value`` to an existing LTSS input period is
    an exact no-op (including scalar broadcast and already-explicit marker), so
    ``Simulation.set_input`` preserves ``_input_epoch`` and warmed caches."""
    if _IN_CSRA_BUILD.get():
        return False
    if not (
        getattr(simulation, "_ltss_init_done", False)
        or getattr(simulation, "parent_branch", None) is not None
    ):
        return False
    if not isinstance(variable_name, str) or (
        not variable_name.startswith("medicaid_ltss_")
        and "_medicaid_ltss_" not in variable_name
    ):
        return False
    if variable_name in (
        "medicaid_ltss_csra",
        "medicaid_ltss_is_hospital_inpatient",
        "medicaid_ltss_long_term_care_insurance_income",
        "medicaid_ltss_home_ownership_share",
        "medicaid_ltss_home_ownership_share_numerator",
        "medicaid_ltss_home_ownership_share_denominator",
        "medicaid_ltss_setting",
        "wy_medicaid_ltss_imd_has_pre_age_21_service_days",
    ):
        return False
    try:
        import numpy as _np_noop
        from policyengine_core import periods as _pe_noop

        bn = simulation.branch_name
        h_n = simulation.get_holder(variable_name)
        if h_n is None or getattr(h_n.variable, "is_neutralized", False):
            return False
        p_o = period if isinstance(period, _pe_noop.Period) else _pe_noop.period(period)
        if p_o not in h_n.get_input_periods(branch_name=bn):
            return False
        prev_v = h_n.get_array(p_o, branch_name=bn)
        if prev_v is None:
            return False
        prev_a = _np_noop.asarray(prev_v)
        new_a = _np_noop.asarray(value)
        if new_a.ndim == 0 and prev_a.ndim > 0:
            new_a = _np_noop.broadcast_to(new_a, prev_a.shape)
        if prev_a.shape != new_a.shape:
            return False
        if _np_noop.issubdtype(prev_a.dtype, _np_noop.floating):
            new_cast = new_a.astype(prev_a.dtype, copy=False)
            if not _np_noop.array_equal(prev_a, new_cast, equal_nan=True):
                return False
            if _np_noop.issubdtype(new_a.dtype, _np_noop.floating):
                arr64 = new_a.astype(_np_noop.float64, copy=False)
                if not _np_noop.array_equal(
                    arr64, new_cast.astype(_np_noop.float64), equal_nan=True
                ):
                    return False
        elif not _np_noop.array_equal(prev_a, new_a):
            return False
        from policyengine_us.tools.ltss_inputs import (
            LTSS_EXPLICIT_MARKER_MAP as _LTSS_EM_NOOP,
            LTSS_PRECISION_MAP as _LTSS_PM_NOOP,
            _compute_residual_f32 as _calc_res_noop,
        )

        if variable_name in _LTSS_PM_NOOP:
            res_h = simulation.get_holder(_LTSS_PM_NOOP[variable_name])
            prev_lo = (
                res_h.get_array(p_o, branch_name=bn)
                if res_h is not None and p_o in res_h.get_input_periods(branch_name=bn)
                else None
            )
            if prev_lo is None:
                return False
            new_lo = _calc_res_noop(new_a)
            if not _np_noop.array_equal(
                _np_noop.asarray(prev_lo),
                _np_noop.asarray(new_lo),
                equal_nan=True,
            ):
                return False
        for mk_nm in (
            _LTSS_EXPLICIT_MARKERS.get(variable_name),
            _LTSS_EM_NOOP.get(variable_name),
            _LTSS_EXPLICIT_MARKER_MAP.get(variable_name),
        ):
            if mk_nm is not None and mk_nm in simulation.tax_benefit_system.variables:
                mk_h = simulation.get_holder(mk_nm)
                if mk_h is None or p_o not in mk_h.get_input_periods(branch_name=bn):
                    return False
                mk_a = mk_h.get_array(p_o, branch_name=bn)
                if mk_a is None or not bool(
                    _np_noop.all(_np_noop.asarray(mk_a, dtype=bool))
                ):
                    return False
        return True
    except Exception:
        return False


def _is_ignored_ltss_set_input(simulation, variable_name, period):
    """Return True when Core's Holder.set_input ignores the write (neutralized,
    deleted, or expired before period.start) so US wrappers leave markers,
    _inputs_set, and macro_cache_read untouched."""
    tbs = getattr(simulation, "tax_benefit_system", None)
    if tbs is None:
        return False
    v_obj = tbs.variables.get(variable_name)
    if v_obj is None:
        return False
    if getattr(v_obj, "is_neutralized", False) or getattr(v_obj, "is_deleted", False):
        return True
    v_end = getattr(v_obj, "end", None)
    if v_end is not None:
        try:
            from policyengine_core import periods as pe_periods

            if str(v_end) < str(pe_periods.period(period).start):
                return True
        except Exception:
            pass
    return False


_LTSS_EXPLICIT_MARKERS = {
    "medicaid_ltss_csra": "medicaid_ltss_csra_explicit_input_marker",
    "ar_medicaid_ltss_is_month_of_institutional_entry": "ar_medicaid_ltss_entry_month_explicit_marker",
    "ok_medicaid_ltss_is_month_of_separation_from_parents": "ok_medicaid_ltss_minor_separation_explicit_marker",
    "ky_medicaid_ltss_is_month_of_separation_from_parents": "ky_medicaid_ltss_minor_separation_explicit_marker",
    "ky_medicaid_ltss_is_month_of_institutional_separation": "ky_medicaid_ltss_institutional_separation_explicit_marker",
    "ky_medicaid_ltss_receives_magi_medicaid": "ky_medicaid_ltss_receives_magi_medicaid_explicit_marker",
    "medicaid_ltss_long_term_care_insurance_income": "medicaid_ltss_ltci_explicit_input_marker",
    "medicaid_ltss_is_initial_eligibility_determination": "medicaid_ltss_initial_determination_explicit_marker",
}


def _ltci_set_input_per_person(
    simulation, super_set_input, variable_name, period, value
):
    """Handle multi-month set_input_divide_by_period on LTCI per person when
    synthetic (non-explicit) monthly rows from another applicant would otherwise
    trigger a spurious Inconsistent input error in Core."""
    ltci_key = "medicaid_ltss_long_term_care_insurance_income"
    mk_key = "medicaid_ltss_ltci_explicit_input_marker"
    if variable_name != ltci_key or not (
        getattr(simulation, "_ltss_init_done", False)
        or getattr(simulation, "parent_branch", None) is not None
    ):
        return False
    tbs = getattr(simulation, "tax_benefit_system", None)
    if tbs is None:
        return False
    ltci_v = tbs.variables.get(ltci_key)
    if ltci_v is None or mk_key not in tbs.variables:
        return False
    if (
        getattr(ltci_v, "definition_period", "month") != "month"
        or getattr(getattr(ltci_v, "set_input", None), "__name__", "")
        != "set_input_divide_by_period"
    ):
        return False
    from policyengine_core import periods as pe_periods

    p_obj = pe_periods.period(period)
    if p_obj.unit == "month":
        return False
    ltci_h = simulation.get_holder(ltci_key)
    mk_h = simulation.get_holder(mk_key)
    if ltci_h is None or mk_h is None:
        return False
    import numpy as np

    bn = simulation.branch_name

    from policyengine_core.holders.helpers import (
        get_stored_input as _core_get_stored_input,
    )

    def _own_branch_input_periods(holder_obj, b_name):
        refresh_only = getattr(holder_obj, "_ltss_formula_refresh_only", ())
        out_ps = set()
        used_storage = False
        for storage in (
            getattr(holder_obj, "_memory_storage", None),
            getattr(holder_obj, "_disk_storage", None),
        ):
            if storage is None:
                continue
            get_kbp = getattr(storage, "get_known_branch_periods", None)
            if callable(get_kbp):
                used_storage = True
                is_der = getattr(storage, "is_derived", None)
                for sb, sp in get_kbp():
                    if (
                        sb == b_name
                        and (b_name, sp) not in refresh_only
                        and not (callable(is_der) and is_der(sp, b_name))
                    ):
                        if _core_get_stored_input(holder_obj, sp, b_name) is None:
                            continue
                        out_ps.add(sp)
        if not used_storage:
            if b_name == "default":
                return {
                    sp
                    for sp in holder_obj.get_input_periods(branch_name=b_name)
                    if (b_name, sp) not in refresh_only
                }
            return set()
        return out_ps

    def _own_branch_input_array(holder_obj, p_in, b_name):
        return _core_get_stored_input(holder_obj, p_in, b_name)

    after_inst = p_obj.start.offset(p_obj.size, p_obj.unit)
    sub_months = []
    cur_m = p_obj.start.period(pe_periods.MONTH)
    while cur_m.start < after_inst:
        sub_months.append(cur_m)
        cur_m = cur_m.offset(1)
    if not sub_months:
        return False
    # Identify formula-refresh-only sub-months on this branch, but defer
    # deleting them until validation succeeds and restore them if Core's
    # super_set_input rejects the write.
    refresh_only_set = getattr(ltci_h, "_ltss_formula_refresh_only", None)
    refresh_only_months = (
        {sm_ro for sm_ro in sub_months if (bn, sm_ro) in refresh_only_set}
        if refresh_only_set
        else set()
    )
    # Match Core's set_input_divide_by_period / get_stored_input: only inspect
    # inputs stored directly on this branch (bn), never inherited parent inputs.
    ltci_in_ps = _own_branch_input_periods(ltci_h, bn) - refresh_only_months
    mk_in_ps = _own_branch_input_periods(mk_h, bn) - refresh_only_months

    n_persons = simulation.populations[ltci_v.entity.key].count

    def _effective_mk_for_sm(sm_p):
        eff = np.zeros(n_persons, dtype=bool)
        found = False
        if sm_p in mk_in_ps:
            m_arr = _own_branch_input_array(mk_h, sm_p, bn)
            if m_arr is not None:
                eff = eff | np.asarray(m_arr, dtype=bool)
                found = True
        for mp_c in mk_in_ps:
            if (
                mp_c.unit != "month"
                and mp_c.start <= sm_p.start
                and mp_c.stop >= sm_p.stop
            ):
                m_arr = _own_branch_input_array(mk_h, mp_c, bn)
                if m_arr is not None:
                    eff = eff | np.asarray(m_arr, dtype=bool)
                    found = True
        return eff if found else None

    has_mixed_synth = False
    for sm in sub_months:
        if sm in ltci_in_ps:
            m_bool = _effective_mk_for_sm(sm)
            if m_bool is not None and not np.all(m_bool):
                has_mixed_synth = True
                break
    if not has_mixed_synth and not refresh_only_months:
        return False
    if (
        getattr(simulation, "read_only", False)
        or ltci_h.variable.is_neutralized
        or (ltci_h.variable.end is not None and p_obj.start.date > ltci_h.variable.end)
    ):
        return False
    # Validate value using Core's own expression evaluator and NaN/array checks
    # BEFORE deleting refresh_only_months or mutating branch state, so rejected
    # inputs (e.g. NaN or invalid expressions) never touch delete_arrays,
    # _inputs_set, _input_epoch, or macro_cache_read.
    val_eval = value
    if ltci_h.variable.value_type in (float, int) and isinstance(val_eval, str):
        from policyengine_core import tools as _pe_tools

        val_eval = _pe_tools.eval_expression(val_eval)
    val_arr = ltci_h._to_array(val_eval, validate_nan=True)

    if not has_mixed_synth:
        saved_refresh = []
        for sm_ro in sub_months:
            if sm_ro in refresh_only_months:
                s_ltci = _own_branch_input_array(ltci_h, sm_ro, bn)
                s_mk = _own_branch_input_array(mk_h, sm_ro, bn)
                saved_refresh.append(
                    (
                        sm_ro,
                        None if s_ltci is None else np.array(s_ltci, copy=True),
                        None if s_mk is None else np.array(s_mk, copy=True),
                    )
                )
                ltci_h.delete_arrays(sm_ro, branch_name=bn)
                mk_h.delete_arrays(sm_ro, branch_name=bn)
                refresh_only_set.discard((bn, sm_ro))
        try:
            super_set_input(ltci_key, p_obj, value)
        except Exception:
            for sm_ro, s_ltci, s_mk in saved_refresh:
                if s_ltci is not None:
                    ltci_h.set_input(sm_ro, s_ltci, branch_name=bn)
                if s_mk is not None:
                    mk_h.set_input(sm_ro, s_mk, branch_name=bn)
                refresh_only_set.add((bn, sm_ro))
            raise
        return True

    existing_vals = {}
    existing_exp = {}
    for sm in sub_months:
        if sm in ltci_in_ps:
            v_sm = _own_branch_input_array(ltci_h, sm, bn)
            if v_sm is not None:
                existing_vals[sm] = np.array(v_sm, copy=True)
                m_sm_eff = _effective_mk_for_sm(sm)
                existing_exp[sm] = (
                    m_sm_eff.copy()
                    if m_sm_eff is not None
                    else np.ones(n_persons, dtype=bool)
                )

    new_vals = {
        sm: (
            existing_vals[sm].copy()
            if sm in existing_vals
            else ltci_h.default_array().copy()
        )
        for sm in sub_months
    }
    new_exp = {
        sm: (
            existing_exp[sm].copy()
            if sm in existing_exp
            else np.zeros(n_persons, dtype=bool)
        )
        for sm in sub_months
    }
    touched_months = set()
    for i in range(n_persons):
        exp_ms = [sm for sm in sub_months if sm in existing_exp and existing_exp[sm][i]]
        unexp_ms = [sm for sm in sub_months if sm not in exp_ms]
        rem_i = np.asarray(val_arr[i], dtype=val_arr.dtype)
        for sm in exp_ms:
            rem_i = rem_i - existing_vals[sm][i]
        if unexp_ms:
            div_i = rem_i / len(unexp_ms)
            for sm in unexp_ms:
                new_vals[sm][i] = div_i
                new_exp[sm][i] = True
                touched_months.add(sm)
        elif rem_i != 0:
            raise ValueError(
                "Inconsistent input: variable {0} has already been set for all months contained in period {1}, and value {2} provided for {1} doesn't match the total ({3}). This error may also be thrown if you try to call set_input twice for the same variable and period.".format(
                    ltci_key, p_obj, val_arr, val_arr - rem_i
                )
            )
    if refresh_only_months:
        for sm_ro in refresh_only_months:
            ltci_h.delete_arrays(sm_ro, branch_name=bn)
            mk_h.delete_arrays(sm_ro, branch_name=bn)
            refresh_only_set.discard((bn, sm_ro))
    if simulation.start_instant is None or simulation.start_instant > p_obj.start:
        simulation.start_instant = p_obj.start
    _fc_ltci = getattr(simulation, "_fast_cache", None)
    for sm in sub_months:
        if sm in touched_months:
            # Call Holder.set_input directly (matching Core's
            # set_input_divide_by_period) so midyear variable.end does not
            # silently drop post-end sub-months of an accepted annual write.
            ltci_h.set_input(sm, new_vals[sm], bn)
            mk_h.set_input(sm, new_exp[sm], bn)
            if isinstance(_fc_ltci, dict):
                _fc_ltci.pop((ltci_key, sm), None)
                _fc_ltci.pop((mk_key, sm), None)
    if isinstance(_fc_ltci, dict):
        _fc_ltci.pop((ltci_key, p_obj), None)
        _fc_ltci.pop((mk_key, p_obj), None)
    try:
        from policyengine_core.holders.helpers import _drop_calculated_overlapping

        _drop_calculated_overlapping(ltci_h, p_obj, bn)
        _drop_calculated_overlapping(mk_h, p_obj, bn)
    except Exception:
        pass
    return True


def _fill_ltci_reformed_missing_rows(simulation, super_set_input):
    """When LTCI preprocessing expanded one applicant's multi-month input into
    monthly arrays while a reform defines a formula or adds/subtracts on
    medicaid_ltss_long_term_care_insurance_income, fill rows that did not
    explicitly supply that month (explicit_input_marker == False) from the
    reformed formula instead of Core's default-value zero padding."""
    ltci_key = "medicaid_ltss_long_term_care_insurance_income"
    mk_key = "medicaid_ltss_ltci_explicit_input_marker"
    tbs = getattr(simulation, "tax_benefit_system", None)
    if tbs is None:
        return False
    ltci_v = tbs.variables.get(ltci_key)
    if ltci_v is None or mk_key not in tbs.variables:
        return False
    has_adds_subs = bool(
        getattr(ltci_v, "adds", None) or getattr(ltci_v, "subtracts", None)
    )
    if not has_adds_subs and not getattr(ltci_v, "formulas", None):
        return False
    updated_any = False
    try:
        import inspect
        import numpy as np

        bn = simulation.branch_name
        ltci_h = simulation.get_holder(ltci_key)
        mk_h = simulation.get_holder(mk_key)
        if ltci_h is None or mk_h is None:
            return False
        mk_in_ps = set(mk_h.get_input_periods(branch_name=bn))
        person = simulation.populations[ltci_v.entity.key]
        parameters = simulation.tax_benefit_system.parameters
        default_val = float(getattr(ltci_v, "default_value", 0.0) or 0.0)
        for lp in sorted(
            ltci_h.get_input_periods(branch_name=bn), key=lambda p_it: p_it.start
        ):
            m_bool = np.zeros(person.count, dtype=bool)
            has_m_info = False
            if lp in mk_in_ps:
                m_arr = mk_h.get_array(lp, branch_name=bn)
                if m_arr is not None:
                    m_bool = m_bool | np.asarray(m_arr, dtype=bool)
                    has_m_info = True
            if lp.unit == "month" and lp.size == 1 and ltci_v.set_input is not None:
                for mp in mk_in_ps:
                    if (
                        mp.unit != "month"
                        and mp.start <= lp.start
                        and mp.stop >= lp.stop
                    ):
                        mp_arr = mk_h.get_array(mp, branch_name=bn)
                        if mp_arr is not None:
                            m_bool = m_bool | np.asarray(mp_arr, dtype=bool)
                            has_m_info = True
            if not has_m_info or not np.any(m_bool) or np.all(m_bool):
                continue
            vfn = ltci_v.get_formula(lp)
            if vfn is None and not has_adds_subs:
                continue
            lp_arr = ltci_h.get_array(lp, branch_name=bn)
            if lp_arr is None:
                continue
            def_for = getattr(ltci_v, "defined_for", None)
            df_mask = None
            if def_for is not None:
                df_raw = simulation.calculate(def_for, lp, map_to=ltci_v.entity.key)
                df_np = np.asarray(df_raw)
                df_mask = df_np.astype(bool) if df_np.dtype == bool else (df_np > 0)
            if df_mask is not None and not np.any(df_mask & (~m_bool)):
                fn_vals = np.full(person.count, default_val, dtype=np.float32)
            else:
                from policyengine_core.simulations.simulation import (
                    _formula_simulation,
                )

                tok_ltci = _formula_simulation.set(simulation)
                try:
                    raw_v = simulation._run_formula(ltci_v, person, lp)
                finally:
                    _formula_simulation.reset(tok_ltci)
                if raw_v is None:
                    fn_vals = np.full(person.count, default_val, dtype=np.float32)
                else:
                    fn_vals = np.broadcast_to(
                        np.asarray(raw_v, dtype=np.float32), (person.count,)
                    ).copy()
            if df_mask is not None:
                fn_vals = np.where(df_mask, fn_vals, np.float32(default_val))
            was_own_branch_in = False
            try:
                from policyengine_core.holders.helpers import (
                    get_stored_input as _ref_gsi,
                )

                was_own_branch_in = _ref_gsi(ltci_h, lp, bn) is not None
            except Exception:
                pass
            upd_arr = np.array(lp_arr, copy=True)
            upd_arr[~m_bool] = fn_vals[~m_bool].astype(upd_arr.dtype)
            super_set_input(ltci_key, lp, upd_arr)
            super_set_input(mk_key, lp, m_bool)
            if bn != "default" and not was_own_branch_in:
                ro_set = getattr(ltci_h, "_ltss_formula_refresh_only", None)
                if not isinstance(ro_set, set):
                    ro_set = set()
                    ltci_h._ltss_formula_refresh_only = ro_set
                ro_set.add((bn, lp))
            updated_any = True
    except Exception:
        pass
    return updated_any


def _after_ltss_set_input(simulation, super_set_input, variable_name, period):
    """Shared LTSS post-set_input marker sync and cache invalidation for Simulation & Microsimulation."""
    if _IN_CSRA_BUILD.get():
        return
    if not (
        getattr(simulation, "_ltss_init_done", False)
        or getattr(simulation, "parent_branch", None) is not None
    ):
        return
    from policyengine_core import periods as pe_periods

    p_obj = pe_periods.period(period)
    try:
        holder = simulation.get_holder(variable_name)
        if holder is not None and getattr(holder.variable, "is_neutralized", False):
            return
        if holder is not None:
            rec = getattr(holder, "_ltss_set_inputs", None)
            holder._ltss_set_inputs = (
                frozenset(rec) if rec is not None else frozenset()
            ) | {(simulation.branch_name, p_obj)}
            ro_s = getattr(holder, "_ltss_formula_refresh_only", None)
            if isinstance(ro_s, set):
                ro_s.discard((simulation.branch_name, p_obj))
    except Exception:
        pass
    if variable_name == "medicaid_ltss_csra":
        rcache_clr = getattr(simulation, "_ltss_csra_resolved_cache", None)
        if isinstance(rcache_clr, dict):
            rcache_clr.clear()
    if variable_name in _LTSS_EXPLICIT_MARKERS:
        try:
            import numpy as np

            n_persons = simulation.populations["person"].count
            super_set_input(
                _LTSS_EXPLICIT_MARKERS[variable_name],
                period,
                np.ones(n_persons, dtype=bool),
            )
        except Exception:
            pass
    # Keep synthesized LTCI carry-forward months (where explicit_input_marker
    # is False for a row) synchronized when an earlier month is updated via
    # set_input, matching Core's natural carry-forward and uprating on isolated rows.
    ltci_key = "medicaid_ltss_long_term_care_insurance_income"
    if variable_name == ltci_key:
        # The sync below uprates by the variable's ``uprating`` and swallows
        # every error; ``set_input`` checked that path before writing
        # (``_check_ltci_uprating_before_writing``).
        try:
            import numpy as np

            bn = simulation.branch_name
            ltci_h = simulation.get_holder(variable_name)
            mk_h = simulation.get_holder("medicaid_ltss_ltci_explicit_input_marker")
            ltci_v = simulation.tax_benefit_system.variables.get(variable_name)
            can_upr = (
                ltci_v is not None
                and getattr(ltci_v, "uprating", None) is not None
                and not getattr(ltci_v, "adds", None)
                and not getattr(ltci_v, "subtracts", None)
            )
            can_car = (
                bool(
                    getattr(
                        simulation.tax_benefit_system,
                        "auto_carry_over_input_variables",
                        True,
                    )
                )
                and ltci_v is not None
                and getattr(ltci_v, "calculate_output", None) is None
                and not getattr(ltci_v, "adds", None)
                and not getattr(ltci_v, "subtracts", None)
            )
            if ltci_h is not None and mk_h is not None and (can_upr or can_car):
                is_single_month = p_obj.unit == "month" and p_obj.size == 1
                direct_arr = ltci_h.get_array(p_obj, branch_name=bn)
                if direct_arr is not None:
                    src_p = p_obj
                    src_arr = direct_arr
                    is_raw_multi = not is_single_month
                else:
                    src_p = p_obj.last_month
                    src_arr = ltci_h.get_array(src_p, branch_name=bn)
                    is_raw_multi = False
                if src_arr is not None:
                    src_np = np.asarray(src_arr, dtype=np.float64)
                    mk_in_ps = set(mk_h.get_input_periods(branch_name=bn))
                    all_in_ps = list(ltci_h.get_input_periods(branch_name=bn))
                    src_key = _core_latest_input_key(src_p, "month")

                    def _ltci_mk_mask_for(op_item):
                        mask_o = np.zeros(src_np.shape, dtype=bool)
                        found_o = False
                        if op_item in mk_in_ps:
                            om_arr = mk_h.get_array(op_item, branch_name=bn)
                            if om_arr is not None:
                                mask_o = mask_o | np.asarray(om_arr, dtype=bool)
                                found_o = True
                        if (
                            op_item.unit == "month"
                            and op_item.size == 1
                            and ltci_v.set_input is not None
                        ):
                            for mp_item in mk_in_ps:
                                if (
                                    mp_item.start <= op_item.start
                                    and mp_item.stop >= op_item.stop
                                ):
                                    mp_arr = mk_h.get_array(mp_item, branch_name=bn)
                                    if mp_arr is not None:
                                        mask_o = mask_o | np.asarray(mp_arr, dtype=bool)
                                        found_o = True
                        return mask_o if found_o else None

                    later_ps = sorted(
                        (
                            lp
                            for lp in all_in_ps
                            if lp.unit == "month"
                            and lp.size == 1
                            and (
                                lp.start >= src_p.start
                                if is_raw_multi
                                else lp.start > src_p.start
                            )
                        ),
                        key=lambda lp: lp.start,
                    )
                    active_rows = np.ones(src_np.shape, dtype=bool)
                    for lp in later_ps:
                        if not np.any(active_rows):
                            break
                        lp_mk = _ltci_mk_mask_for(lp)
                        m_bool = (
                            lp_mk
                            if lp_mk is not None
                            else np.zeros(src_np.shape, dtype=bool)
                        )
                        synth_rows = active_rows & (~m_bool)
                        src_is_upr = (
                            can_upr and src_p.unit == "month" and src_p.start < lp.start
                        )
                        if not (src_is_upr or can_car):
                            continue
                        for op in all_in_ps:
                            if op == src_p or op == lp:
                                continue
                            op_is_upr = (
                                can_upr and op.unit == "month" and op.start < lp.start
                            )
                            op_key = _core_latest_input_key(op, "month")
                            op_beats_src = (
                                (op_is_upr and not src_is_upr)
                                or (op_is_upr and src_is_upr and op_key > src_key)
                                or (
                                    can_car
                                    and (not op_is_upr)
                                    and (not src_is_upr)
                                    and op.start <= lp.start
                                    and op_key > src_key
                                )
                            )
                            if op_beats_src:
                                op_mk = _ltci_mk_mask_for(op)
                                if op_mk is not None:
                                    synth_rows = synth_rows & (~op_mk)
                                else:
                                    synth_rows = np.zeros_like(synth_rows, dtype=bool)
                        if np.any(synth_rows) and ltci_v.get_formula(lp) is None:
                            lp_arr = ltci_h.get_array(lp, branch_name=bn)
                            if lp_arr is not None:
                                # Core only uprates same-unit (month->month) carry;
                                # cross-unit raw annual/multi-unit carry uses factor 1.0.
                                fac = (
                                    _core_uprating_factor(
                                        simulation.tax_benefit_system.parameters,
                                        ltci_v.uprating,
                                        src_p.start,
                                        lp.start,
                                        user=f"Variable {ltci_v.name}",
                                    )
                                    if (
                                        can_upr
                                        and src_p.unit == "month"
                                        and src_p.start < lp.start
                                    )
                                    else 1.0
                                )
                                upd_arr = np.array(lp_arr, copy=True)
                                upd_arr[synth_rows] = (src_np[synth_rows] * fac).astype(
                                    upd_arr.dtype
                                )
                                _tok_synth = _IN_CSRA_BUILD.set(True)
                                try:
                                    super_set_input(variable_name, lp, upd_arr)
                                finally:
                                    _IN_CSRA_BUILD.reset(_tok_synth)
                        if _core_latest_input_key(lp, "month") > src_key:
                            active_rows = active_rows & (~m_bool)
        except Exception:
            pass
    tbs = simulation.tax_benefit_system
    tbs_vars = tbs.variables
    ltci_v_ref = tbs_vars.get(ltci_key)
    ltci_is_reformed_formula = (
        variable_name != ltci_key
        and ltci_v_ref is not None
        and (
            bool(getattr(ltci_v_ref, "formulas", None))
            or bool(getattr(ltci_v_ref, "adds", None))
            or bool(getattr(ltci_v_ref, "subtracts", None))
        )
    )
    if (
        "medicaid_ltss" not in variable_name
        and not ltci_is_reformed_formula
        and hasattr(simulation, "_ltss_ever_computed")
        and hasattr(simulation, "_ltss_has_any_input")
        and not (simulation._ltss_ever_computed or simulation._ltss_has_any_input)
    ):
        return
    _ltss_cache_n = len(tbs_vars)
    _cached_ltss = getattr(tbs, "_cached_all_ltss_dep_names", None)
    if _cached_ltss is None or _cached_ltss[0] != _ltss_cache_n:
        _all_ltss_tuple = tuple(
            v_name
            for v_name in tbs_vars
            if "medicaid_ltss" in v_name
            and not v_name.endswith("_explicit_marker")
            and not v_name.endswith("_explicit_input_marker")
        )
        tbs._cached_all_ltss_dep_names = (_ltss_cache_n, _all_ltss_tuple)
    else:
        _all_ltss_tuple = _cached_ltss[1]
    all_ltss_deps = [v_name for v_name in _all_ltss_tuple if v_name != variable_name]

    def _existing_holder(v_name):
        v_obj = tbs_vars.get(v_name)
        if v_obj is None:
            return None
        pop = simulation.populations.get(v_obj.entity.key)
        if pop is None:
            return None
        return getattr(pop, "_holders", {}).get(v_name)

    _in_active_formula = False
    try:
        from policyengine_core.simulations.simulation import (
            _formula_simulation as _fs_inv,
        )

        _in_active_formula = _fs_inv.get() is not None
    except Exception:
        pass
    _ltss_upstream_non_ltss = (
        "age",
        "birth_year",
        "social_security_birth_month",
        "social_security_birth_day",
        "monthly_age",
        "is_ssi_aged_blind_disabled",
        "is_in_foster_care",
        "is_child_of_medicaid_caretaker",
        "current_pregnancy_month",
        "pregnant_months",
        "is_pregnant",
        "state_code",
        "state_code_str",
        "county",
        "county_str",
        "county_fips",
    )
    should_invalidate = (
        "medicaid_ltss" in variable_name
        or ltci_is_reformed_formula
        or variable_name in _ltss_upstream_non_ltss
    )
    # For general non-LTSS upstream inputs (e.g., interest_income, state_fips,
    # unemployment_compensation) on a top-level root simulation where Core does
    # not perform branch dependency invalidation, invalidate cached LTSS outputs.
    # On child branches (where Core's selective _drop_values_that_may_depend_on
    # already drops true dependents while preserving unrelated older caches) or
    # inside active formula evaluations, do not blindly evict unrelated LTSS caches.
    if (
        not should_invalidate
        and getattr(simulation, "parent_branch", None) is None
        and not _in_active_formula
    ):
        branch = simulation.branch_name
        fc = getattr(simulation, "_fast_cache", None)
        if isinstance(fc, dict):
            for ck in fc:
                if (
                    isinstance(ck, tuple)
                    and len(ck) >= 2
                    and isinstance(ck[0], str)
                    and "medicaid_ltss" in ck[0]
                ):
                    should_invalidate = True
                    break
        if not should_invalidate:
            for dep_v in all_ltss_deps:
                dh = _existing_holder(dep_v)
                if dh is not None and dh.get_known_periods(branch_name=branch):
                    should_invalidate = True
                    break
    if should_invalidate:
        branch_cur = simulation.branch_name
        touched_deps = set(all_ltss_deps)
        branch_has_computed_ltss = False
        fc = getattr(simulation, "_fast_cache", None)
        if isinstance(fc, dict):
            for ck in fc:
                if (
                    isinstance(ck, tuple)
                    and len(ck) >= 2
                    and isinstance(ck[0], str)
                    and "medicaid_ltss" in ck[0]
                ):
                    branch_has_computed_ltss = True
                    break
        if not branch_has_computed_ltss:
            for dep_v in all_ltss_deps:
                dh = _existing_holder(dep_v)
                if dh is None:
                    continue
                mem_st = getattr(dh, "_memory_storage", None)
                disk_st = getattr(dh, "_disk_storage", None)
                for kp in dh.get_known_periods(branch_name=branch_cur):
                    if (
                        mem_st is not None
                        and mem_st.has(kp, branch_cur)
                        and mem_st.is_derived(kp, branch_cur)
                    ) or (
                        disk_st is not None
                        and disk_st.has(kp, branch_cur)
                        and disk_st.is_derived(kp, branch_cur)
                    ):
                        branch_has_computed_ltss = True
                        break
                if branch_has_computed_ltss:
                    break
        if branch_has_computed_ltss:
            for pop in getattr(simulation, "populations", {}).values():
                for h_name in getattr(pop, "_holders", {}):
                    if h_name != variable_name and not h_name.endswith(
                        "_explicit_marker"
                    ):
                        touched_deps.add(h_name)
            if isinstance(fc, dict):
                for ck in list(fc.keys()):
                    if (
                        isinstance(ck, tuple)
                        and len(ck) >= 2
                        and isinstance(ck[0], str)
                        and ck[0] != variable_name
                        and not ck[0].endswith("_explicit_marker")
                    ):
                        touched_deps.add(ck[0])
        _invalidate_ltss_computed_dependents(
            simulation, variable_name, p_obj, list(touched_deps)
        )
    if ltci_is_reformed_formula:
        if _fill_ltci_reformed_missing_rows(simulation, super_set_input):
            _invalidate_ltss_computed_dependents(
                simulation, ltci_key, p_obj, list(all_ltss_deps)
            )


_INITIAL_DEFAULT_FLAG_MARKERS = {
    "ar_medicaid_ltss_is_month_of_institutional_entry": "ar_medicaid_ltss_entry_month_explicit_marker",
    "ok_medicaid_ltss_is_month_of_separation_from_parents": "ok_medicaid_ltss_minor_separation_explicit_marker",
    "ky_medicaid_ltss_is_month_of_separation_from_parents": "ky_medicaid_ltss_minor_separation_explicit_marker",
    "ky_medicaid_ltss_is_month_of_institutional_separation": "ky_medicaid_ltss_institutional_separation_explicit_marker",
    "medicaid_ltss_is_initial_eligibility_determination": "medicaid_ltss_initial_determination_explicit_marker",
}


def _resolve_sparse_initial_flag(simulation, variable_name, period, raw):
    """Evaluate current variable semantics for persons who omitted a sparse timing flag."""
    marker_name = _INITIAL_DEFAULT_FLAG_MARKERS.get(variable_name)
    if marker_name is None:
        return raw
    variable = simulation.tax_benefit_system.variables.get(variable_name)
    if (
        variable is None
        or getattr(variable, "is_neutralized", False)
        or getattr(variable, "is_deleted", False)
    ):
        return raw
    try:
        ab = simulation.tax_benefit_system.parameters(period).gov.abolitions
        if variable_name in ab and bool(ab[variable_name]):
            return raw
    except Exception:
        pass
    branch = getattr(simulation, "branch_name", "default")
    flag_h = simulation.get_holder(variable_name)
    marker_h = simulation.get_holder(marker_name)
    if flag_h is None or marker_h is None:
        return raw
    flag_inputs = set(flag_h.get_input_periods(branch_name=branch))
    marker_inputs = set(marker_h.get_input_periods(branch_name=branch))
    if not marker_inputs:
        return raw
    import numpy as np

    period_is_input = period in flag_inputs
    if period_is_input:
        if period not in marker_inputs:
            return raw
        explicit_mask = np.asarray(
            simulation.calculate(marker_name, period), dtype=bool
        )
        if np.all(explicit_mask):
            return raw
    else:
        # When period has no direct input on a formula-free variable with
        # auto_carry_over_input_variables, Core carried over from the latest
        # earlier input period, which may be sparsely padded for omitted rows.
        has_active_calc = (
            variable.get_formula(period) is not None
            or bool(getattr(variable, "adds", None))
            or bool(getattr(variable, "subtracts", None))
            or variable.calculate_output is not None
        )
        if has_active_calc or not getattr(
            simulation.tax_benefit_system,
            "auto_carry_over_input_variables",
            False,
        ):
            return raw
        if not any(
            kp.start <= period.start and kp in marker_inputs for kp in flag_inputs
        ):
            return raw
        explicit_mask = np.zeros(raw.shape, dtype=bool)
    in_flight = getattr(simulation, "_ltss_sparse_flag_in_flight", None)
    if in_flight is None:
        in_flight = set()
        simulation._ltss_sparse_flag_in_flight = in_flight
    key = (variable_name, period)
    if key in in_flight:
        return raw
    in_flight.add(key)
    try:
        if variable.end is not None and str(variable.end) < str(period.start):
            fallback = simulation._cast_formula_result(flag_h.default_array(), variable)
        else:
            df_mask = None
            if variable.defined_for is not None:
                df_var = simulation.tax_benefit_system.get_variable(
                    variable.defined_for
                )
                if df_var is not None:
                    variable.check_defined_for_variable(df_var)
                df_mask = (
                    simulation.calculate(
                        variable.defined_for, period, map_to=variable.entity.key
                    )
                    > 0
                )
                if np.all(~df_mask):
                    fallback = simulation._cast_formula_result(
                        flag_h.default_array(), variable
                    )
                    return np.where(explicit_mask, raw, fallback)
            from policyengine_core.simulations.simulation import _formula_simulation

            population = simulation.get_variable_population(variable_name)
            token = _formula_simulation.set(simulation)
            try:
                fb_raw = simulation._run_formula(variable, population, period)
            finally:
                _formula_simulation.reset(token)
            if fb_raw is None:
                fb_raw = flag_h.default_array()
                if (
                    getattr(
                        simulation.tax_benefit_system,
                        "auto_carry_over_input_variables",
                        False,
                    )
                    and variable.calculate_output is None
                ):
                    earlier_inputs = sorted(
                        (
                            kp
                            for kp in flag_h.get_input_periods(branch_name=branch)
                            if kp != period and kp.start <= period.start
                        ),
                        key=lambda p: (
                            p.unit == variable.definition_period,
                            p.start,
                            p.stop,
                        ),
                        reverse=True,
                    )
                    if earlier_inputs:
                        fb_arr = np.array(fb_raw, copy=True)
                        resolved = np.array(explicit_mask, dtype=bool, copy=True)
                        marker_inputs = set(
                            marker_h.get_input_periods(branch_name=branch)
                        )
                        for kp in earlier_inputs:
                            if np.all(resolved):
                                break
                            kp_vals = flag_h.get_array(kp, branch_name=branch)
                            if kp_vals is None:
                                continue
                            if kp in marker_inputs:
                                kp_exp = np.asarray(
                                    marker_h.get_array(kp, branch_name=branch),
                                    dtype=bool,
                                )
                            else:
                                kp_exp = np.ones(fb_arr.shape, dtype=bool)
                            take = (~resolved) & kp_exp
                            if np.any(take):
                                fb_arr = np.where(take, kp_vals, fb_arr)
                                resolved = resolved | take
                        fb_raw = fb_arr
            if df_mask is not None:
                fb_raw = np.where(df_mask, fb_raw, variable.default_value)
            fallback = simulation._cast_formula_result(fb_raw, variable)
        return np.where(explicit_mask, raw, fallback)
    finally:
        in_flight.discard(key)


def _resolve_sparse_ltci_unmaterialized(simulation, period, raw):
    """Match isolated Core fallback per person for unmaterialized LTCI months.

    When mixed-person LTCI situations synthesize monthly carry values for one
    person alongside another person's raw non-month (e.g., annual) inputs under
    uprating, Core's cross-period fallback on later unmaterialized months
    (such as January of the next year) would otherwise pick a synthetic month
    and uprate it instead of carrying the person's explicit annual input.
    """
    import numpy as np

    ltci_key = "medicaid_ltss_long_term_care_insurance_income"
    ltci_v = simulation.tax_benefit_system.variables.get(ltci_key)
    if (
        ltci_v is None
        or getattr(ltci_v, "is_neutralized", False)
        or getattr(ltci_v, "is_deleted", False)
    ):
        return raw
    ltci_end = getattr(ltci_v, "end", None)
    if ltci_end is not None and str(ltci_end) < str(period.start):
        return raw
    try:
        ab = simulation.tax_benefit_system.parameters(period).gov.abolitions
        if ltci_key in ab and bool(ab[ltci_key]):
            return raw
    except Exception:
        pass
    if (
        getattr(ltci_v, "definition_period", None) != period.unit
        or ltci_v.get_formula(period) is not None
        or bool(getattr(ltci_v, "adds", None))
        or bool(getattr(ltci_v, "subtracts", None))
    ):
        return raw
    can_upr = getattr(ltci_v, "uprating", None) is not None
    can_car = (
        bool(
            getattr(
                simulation.tax_benefit_system,
                "auto_carry_over_input_variables",
                True,
            )
        )
        and getattr(ltci_v, "calculate_output", None) is None
    )
    if not (can_upr or can_car):
        return raw
    ltci_h = simulation.get_holder(ltci_key)
    mk_h = simulation.get_holder("medicaid_ltss_ltci_explicit_input_marker")
    if ltci_h is None or mk_h is None:
        return raw
    bn = getattr(simulation, "branch_name", "default")
    ltci_in_ps = list(ltci_h.get_input_periods(branch_name=bn))
    if not ltci_in_ps:
        return raw
    mk_in_ps = set(mk_h.get_input_periods(branch_name=bn))
    if not mk_in_ps:
        return raw
    has_sparse = False
    mk_cache = {}
    for kp in ltci_in_ps:
        if kp in mk_in_ps:
            m_arr = mk_h.get_array(kp, branch_name=bn)
            if m_arr is not None:
                m_bool = np.asarray(m_arr, dtype=bool)
                mk_cache[kp] = m_bool
                if not np.all(m_bool):
                    has_sparse = True
        elif kp.unit == "month" and kp.size == 1:
            cov_m = [
                mp for mp in mk_in_ps if mp.start <= kp.start and mp.stop >= kp.stop
            ]
            if cov_m:
                m_comb = np.zeros(raw.shape, dtype=bool)
                for mp in cov_m:
                    m_arr = mk_h.get_array(mp, branch_name=bn)
                    if m_arr is not None:
                        m_comb = m_comb | np.asarray(m_arr, dtype=bool)
                mk_cache[kp] = m_comb
                if not np.all(m_comb):
                    has_sparse = True
            else:
                # Synthesized carry-forward period without any explicit marker.
                mk_cache[kp] = np.zeros(raw.shape, dtype=bool)
                has_sparse = True
    if period in ltci_in_ps:
        cur_mk = mk_cache.get(period)
        if cur_mk is not None and np.all(cur_mk):
            return raw
        if not has_sparse:
            return raw
    elif not has_sparse:
        return raw
    default_val = float(getattr(ltci_v, "default_value", 0.0) or 0.0)
    out = np.full(raw.shape, default_val, dtype=np.float64)
    resolved = np.zeros(raw.shape, dtype=bool)
    if period in ltci_in_ps:
        cur_mk = mk_cache.get(period)
        if cur_mk is not None and np.any(cur_mk):
            out = np.where(cur_mk, np.asarray(raw, dtype=np.float64), out)
            resolved = resolved | cur_mk
    all_true = np.ones(raw.shape, dtype=bool)
    if can_upr:
        upr_ps = sorted(
            (kp for kp in ltci_in_ps if kp.unit == "month" and kp.start < period.start),
            key=lambda p: _core_latest_input_key(p, "month"),
            reverse=True,
        )
        for kp in upr_ps:
            if np.all(resolved):
                break
            kp_exp = mk_cache.get(kp, all_true)
            take = (~resolved) & kp_exp
            if np.any(take):
                kp_vals = ltci_h.get_array(kp, branch_name=bn)
                if kp_vals is not None:
                    fac = _core_uprating_factor(
                        simulation.tax_benefit_system.parameters,
                        ltci_v.uprating,
                        kp.start,
                        period.start,
                        user=f"Variable {ltci_v.name}",
                    )
                    out = np.where(
                        take, np.asarray(kp_vals, dtype=np.float64) * fac, out
                    )
                    resolved = resolved | take
    if can_car and not np.all(resolved):
        car_ps = sorted(
            (kp for kp in ltci_in_ps if kp != period and kp.start <= period.start),
            key=lambda p: _core_latest_input_key(p, "month"),
            reverse=True,
        )
        for kp in car_ps:
            if np.all(resolved):
                break
            kp_exp = mk_cache.get(kp, all_true)
            take = (~resolved) & kp_exp
            if np.any(take):
                kp_vals = ltci_h.get_array(kp, branch_name=bn)
                if kp_vals is not None:
                    out = np.where(take, np.asarray(kp_vals, dtype=np.float64), out)
                    resolved = resolved | take
    def_for = getattr(ltci_v, "defined_for", None)
    if def_for is not None:
        df_raw = simulation.calculate(def_for, period, map_to=ltci_v.entity.key)
        df_np = np.asarray(df_raw)
        df_mask = df_np.astype(bool) if df_np.dtype == bool else (df_np > 0)
        out = np.where(df_mask, out, default_val)
    return out.astype(raw.dtype)


def _install_sparse_initial_flag_hook():
    orig_calc = CoreSimulation._calculate
    if getattr(orig_calc, "_resolves_ltss_sparse_initial_flags", False):
        return

    from contextvars import ContextVar
    from functools import wraps

    _in_ny_req_resolve = ContextVar("_in_ny_req_resolve", default=frozenset())

    @wraps(orig_calc)
    def _calculate_with_sparse_initial_flags(self, variable_name, period=None):
        result = orig_calc(self, variable_name, period)
        if (
            period is not None
            and variable_name == "medicaid_ltss_csra"
            and getattr(period, "unit", None) == "month"
        ):
            import numpy as np

            csra_v = self.tax_benefit_system.variables.get("medicaid_ltss_csra")
            csra_h = self.get_holder("medicaid_ltss_csra")
            csra_active = (
                csra_v is not None
                and not getattr(csra_v, "is_neutralized", False)
                and not getattr(csra_v, "is_deleted", False)
                and (
                    getattr(csra_v, "end", None) is None
                    or str(getattr(csra_v, "end", None)) >= str(period.start)
                )
            )
            if csra_active:
                try:
                    ab = self.tax_benefit_system.parameters(period).gov.abolitions
                    if "medicaid_ltss_csra" in ab and bool(ab["medicaid_ltss_csra"]):
                        csra_active = False
                except Exception:
                    pass
            bn = getattr(self, "branch_name", "default")
            if (
                csra_active
                and csra_h is not None
                and "medicaid_ltss_csra_cents" in self.tax_benefit_system.variables
                and "medicaid_ltss_csra_explicit_input_marker"
                in self.tax_benefit_system.variables
            ):
                csra_in_ps = set(csra_h.get_input_periods(branch_name=bn))
                mk_csra_h = self.get_holder("medicaid_ltss_csra_explicit_input_marker")
                mk_csra_in_ps = (
                    set(mk_csra_h.get_input_periods(branch_name=bn))
                    if mk_csra_h is not None
                    else set()
                )

                def _csra_period_key(cp_k):
                    try:
                        from policyengine_core.simulations.simulation import (
                            _latest_input_key,
                        )

                        return _latest_input_key(cp_k, csra_v.definition_period)
                    except Exception:
                        return (
                            cp_k.unit == csra_v.definition_period,
                            cp_k.start,
                            cp_k.stop,
                            str(cp_k),
                        )

                def _csra_uprating_val(param_u, inst_u):
                    try:
                        from policyengine_core.simulations.simulation import (
                            _uprating_index_value,
                        )

                        return _uprating_index_value(param_u, inst_u)
                    except Exception:
                        v_u = param_u(inst_u)
                        if v_u is not None:
                            return v_u
                        defs_u = [
                            v_i
                            for v_i in getattr(param_u, "values_list", [])
                            if v_i.value is not None
                        ]
                        if not defs_u:
                            return None
                        i_s = str(inst_u)
                        for v_i in defs_u:
                            if v_i.instant_str <= i_s:
                                return v_i.value
                        return defs_u[-1].value

                def _csra_defined_for_mask():
                    if getattr(csra_v, "defined_for", None) is None:
                        return None
                    df_var = self.tax_benefit_system.get_variable(csra_v.defined_for)
                    if df_var is not None and hasattr(
                        csra_v, "check_defined_for_variable"
                    ):
                        csra_v.check_defined_for_variable(df_var)
                    return (
                        np.asarray(
                            self.calculate(
                                csra_v.defined_for,
                                period,
                                map_to=csra_v.entity.key,
                            )
                        )
                        > 0
                    )

                def _exp_mask_c(cp_i, shape_c):
                    if cp_i in mk_csra_in_ps:
                        m_a = mk_csra_h.get_array(cp_i, branch_name=bn)
                        if m_a is not None:
                            return np.asarray(m_a, dtype=bool)
                    if (
                        getattr(cp_i, "unit", None) == "year"
                        and cp_i.first_month in mk_csra_in_ps
                    ):
                        m_a = mk_csra_h.get_array(cp_i.first_month, branch_name=bn)
                        if m_a is not None:
                            return np.asarray(m_a, dtype=bool)
                    return np.ones(shape_c, dtype=bool)

                def _reconstruct_csra_carry(up_to_p, shape_c, default_c):
                    out_c = np.full(shape_c, default_c, dtype=np.float64)
                    found_c = np.zeros(shape_c, dtype=bool)

                    if csra_v.uprating is not None:
                        if hasattr(csra_v, "check_uprating_value_type"):
                            csra_v.check_uprating_value_type()
                        from policyengine_core.parameters import get_parameter

                        upr_param = get_parameter(
                            self.tax_benefit_system.parameters, csra_v.uprating
                        )
                        val_cur = _csra_uprating_val(upr_param, up_to_p.start)
                        upr_ps = sorted(
                            (
                                cp
                                for cp in csra_in_ps
                                if cp.unit == csra_v.definition_period
                                and cp.start < up_to_p.start
                            ),
                            key=_csra_period_key,
                            reverse=True,
                        )
                        for cp in upr_ps:
                            if np.all(found_c):
                                break
                            c_arr = csra_h.get_array(cp, branch_name=bn)
                            if c_arr is None:
                                continue
                            take_c = (~found_c) & _exp_mask_c(cp, shape_c)
                            if np.any(take_c):
                                val_last = _csra_uprating_val(upr_param, cp.start)
                                if val_last is None or val_cur is None or val_last == 0:
                                    u_fac = 1.0
                                else:
                                    u_fac = float(val_cur) / float(val_last)
                                out_c = np.where(
                                    take_c,
                                    (
                                        np.asarray(c_arr, dtype=np.float32)
                                        * np.float32(u_fac)
                                    ).astype(np.float64),
                                    out_c,
                                )
                                found_c = found_c | take_c

                    if (
                        not np.all(found_c)
                        and getattr(
                            self.tax_benefit_system,
                            "auto_carry_over_input_variables",
                            True,
                        )
                        and getattr(csra_v, "calculate_output", None) is None
                    ):
                        cand_ps = sorted(
                            (
                                cp
                                for cp in csra_in_ps
                                if cp.start <= up_to_p.start
                                and (
                                    cp != up_to_p or cp.unit != csra_v.definition_period
                                )
                            ),
                            key=_csra_period_key,
                            reverse=True,
                        )
                        for cp in cand_ps:
                            if np.all(found_c):
                                break
                            c_arr = csra_h.get_array(cp, branch_name=bn)
                            if c_arr is None:
                                continue
                            take_c = (~found_c) & _exp_mask_c(cp, shape_c)
                            if np.any(take_c):
                                out_c = np.where(
                                    take_c,
                                    np.asarray(c_arr, dtype=np.float64),
                                    out_c,
                                )
                                found_c = found_c | take_c
                    return out_c

                if period in csra_in_ps and period in mk_csra_in_ps:
                    explicit_dollar_mask = np.asarray(
                        self.calculate(
                            "medicaid_ltss_csra_explicit_input_marker", period
                        ),
                        dtype=bool,
                    )
                    if not np.all(explicit_dollar_mask):
                        df_mask = _csra_defined_for_mask()
                        need_formula = (
                            ~explicit_dollar_mask
                            if df_mask is None
                            else ((~explicit_dollar_mask) & df_mask)
                        )
                        if not np.any(need_formula):
                            f_arr = np.full(
                                result.shape,
                                float(csra_v.default_value),
                                dtype=np.float64,
                            )
                        else:
                            person_pop = self.populations[csra_v.entity.key]
                            raw_f = self._run_formula(csra_v, person_pop, period)
                            if raw_f is not None:
                                f_arr = np.broadcast_to(
                                    np.asarray(raw_f, dtype=np.float64),
                                    result.shape,
                                )
                            else:
                                f_arr = _reconstruct_csra_carry(
                                    period,
                                    result.shape,
                                    float(csra_v.default_value),
                                )
                        if df_mask is not None:
                            f_arr = np.where(
                                df_mask, f_arr, float(csra_v.default_value)
                            )
                        resolved = np.where(
                            explicit_dollar_mask,
                            np.asarray(result, dtype=np.float64),
                            f_arr,
                        ).astype(result.dtype)
                        resolved = np.array(resolved, copy=True)
                        resolved.setflags(write=False)
                        if (
                            csra_v.get_formula(period) is None
                            and not getattr(csra_v, "adds", None)
                            and not getattr(csra_v, "subtracts", None)
                        ):
                            try:
                                csra_h.put_in_cache(resolved, period, bn, derived=True)
                            except Exception:
                                pass
                        rcache = getattr(self, "_ltss_csra_resolved_cache", None)
                        if not isinstance(rcache, dict):
                            rcache = {}
                            self._ltss_csra_resolved_cache = rcache
                        bs_fn_c = getattr(csra_h, "_branch_storing", None)
                        rcache[(id(csra_h), bn, period)] = (
                            (
                                getattr(self, "_input_epoch", None),
                                getattr(self, "_inputs_set", None),
                                getattr(self, "_ltss_csra_del_epoch", 0),
                            ),
                            bs_fn_c(period, bn) if callable(bs_fn_c) else None,
                            resolved,
                        )
                        fc = getattr(self, "_fast_cache", None)
                        if isinstance(fc, dict):
                            fc[(variable_name, period)] = resolved
                        return resolved
                elif (
                    period not in csra_in_ps
                    and csra_in_ps
                    and mk_csra_in_ps
                    and csra_v.get_formula(period) is None
                    and not getattr(csra_v, "adds", None)
                    and not getattr(csra_v, "subtracts", None)
                    and getattr(csra_v, "calculate_output", None) is None
                ):
                    earlier_in = [
                        cp
                        for cp in csra_in_ps
                        if cp.start <= period.start
                        and (cp != period or cp.unit != csra_v.definition_period)
                    ]
                    if earlier_in:
                        has_sparse_prior = any(
                            not np.all(_exp_mask_c(cp, result.shape))
                            for cp in earlier_in
                        )
                        if has_sparse_prior:
                            df_mask = _csra_defined_for_mask()
                            resolved64 = _reconstruct_csra_carry(
                                period,
                                result.shape,
                                float(csra_v.default_value),
                            )
                            if df_mask is not None:
                                resolved64 = np.where(
                                    df_mask,
                                    resolved64,
                                    float(csra_v.default_value),
                                )
                            resolved = resolved64.astype(result.dtype)
                            resolved = np.array(resolved, copy=True)
                            resolved.setflags(write=False)
                            try:
                                csra_h.put_in_cache(resolved, period, bn, derived=True)
                            except Exception:
                                pass
                            fc = getattr(self, "_fast_cache", None)
                            if isinstance(fc, dict):
                                fc[(variable_name, period)] = resolved
                            return resolved
        if (
            period is not None
            and variable_name == "medicaid_ltss_long_term_care_insurance_income"
            and getattr(period, "unit", None) == "month"
            and getattr(period, "size", None) == 1
        ):
            import numpy as np

            resolved = _resolve_sparse_ltci_unmaterialized(self, period, result)
            if not np.array_equal(resolved, result):
                resolved = np.array(resolved, copy=True)
                resolved.setflags(write=False)
                ltci_h = self.get_holder(variable_name)
                if ltci_h is not None:
                    bn = getattr(self, "branch_name", "default")
                    if period not in set(ltci_h.get_input_periods(branch_name=bn)):
                        try:
                            ltci_h.put_in_cache(resolved, period, bn, derived=True)
                        except Exception:
                            pass
                fc = getattr(self, "_fast_cache", None)
                if isinstance(fc, dict):
                    fc[(variable_name, period)] = resolved
            return resolved
        if (
            period is not None
            and variable_name in _INITIAL_DEFAULT_FLAG_MARKERS
            and getattr(period, "unit", None) == "month"
        ):
            import numpy as np

            resolved = _resolve_sparse_initial_flag(self, variable_name, period, result)
            if not np.array_equal(resolved, result):
                resolved = np.array(resolved, copy=True)
                resolved.setflags(write=False)
                flag_h = self.get_holder(variable_name)
                if flag_h is not None:
                    bn = getattr(self, "branch_name", "default")
                    if period not in set(flag_h.get_input_periods(branch_name=bn)):
                        try:
                            flag_h.put_in_cache(resolved, period, bn, derived=True)
                        except Exception:
                            pass
                fc = getattr(self, "_fast_cache", None)
                if isinstance(fc, dict):
                    fc[(variable_name, period)] = resolved
            elif isinstance(resolved, np.ndarray) and resolved.flags.writeable:
                resolved = np.array(resolved, copy=True)
                resolved.setflags(write=False)
            return resolved
        if (
            period is not None
            and variable_name
            in (
                "ny_tax_unit_is_required_to_file",
                "ny_itemizes",
                "ny_elects_tuition_credit_when_itemizing",
                "separate_filer_itemizes",
                "tax_unit_itemizes",
            )
            and getattr(period, "unit", None) == "year"
        ):
            ny_req_v = self.tax_benefit_system.variables.get(variable_name)
            ny_req_abolished = False
            if (
                ny_req_v is not None
                and not getattr(ny_req_v, "is_neutralized", False)
                and not getattr(ny_req_v, "is_deleted", False)
            ):
                try:
                    ab_ny = self.tax_benefit_system.parameters(period).gov.abolitions
                    if variable_name in ab_ny and bool(ab_ny[variable_name]):
                        ny_req_abolished = True
                except Exception:
                    pass
            if (
                ny_req_v is not None
                and not ny_req_abolished
                and not getattr(ny_req_v, "is_neutralized", False)
                and not getattr(ny_req_v, "is_deleted", False)
            ):
                from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                    _tax_unit_explicit_input_mask,
                )

                explicit_req = _tax_unit_explicit_input_mask(
                    self.tax_unit, variable_name, period
                )
                ny_req_has_calc_out = (
                    getattr(ny_req_v, "calculate_output", None) is not None
                )
                ny_req_has_formula = bool(
                    ny_req_v.get_formula(period) is not None
                    or ny_req_v.adds
                    or ny_req_v.subtracts
                )
                if (
                    variable_name == "separate_filer_itemizes"
                    and not ny_req_has_formula
                    and not getattr(self, "_is_fed_hoh_probe", False)
                ):
                    resolve_key_sfi = (id(self), variable_name, period)
                    in_resolve_sfi = _in_ny_req_resolve.get()
                    if resolve_key_sfi not in in_resolve_sfi:
                        tok_sfi = _in_ny_req_resolve.set(
                            in_resolve_sfi | {resolve_key_sfi}
                        )
                        try:
                            import numpy as np
                            from policyengine_us.variables.household.demographic.tax_unit.separate_filer_itemizes import (
                                compute_effective_separate_filer_itemizes,
                            )

                            eff_sfi = compute_effective_separate_filer_itemizes(
                                self.tax_unit,
                                period,
                                self.tax_benefit_system.parameters,
                                raw_result=result,
                                explicit_mask=explicit_req,
                            )
                            resolved = np.array(
                                eff_sfi, dtype=ny_req_v.dtype, copy=True
                            )
                            resolved.setflags(write=False)
                            fc = getattr(self, "_fast_cache", None)
                            if isinstance(fc, dict):
                                fc[(variable_name, period)] = resolved
                            return resolved
                        finally:
                            _in_ny_req_resolve.reset(tok_sfi)
                if (
                    variable_name == "ny_elects_tuition_credit_when_itemizing"
                    and not ny_req_has_formula
                    and not ny_req_has_calc_out
                    and not explicit_req.all()
                ):
                    import numpy as np
                    from policyengine_core.periods import YEAR as _NY_YEAR
                    from policyengine_core.simulations.simulation import (
                        _latest_input_key as _ny_latest_key,
                    )

                    tbs_co = getattr(self, "tax_benefit_system", None)
                    if tbs_co is None or getattr(
                        tbs_co, "auto_carry_over_input_variables", True
                    ):
                        tu_holder = self.get_holder(variable_name)
                        if tu_holder is not None:
                            vis_bns = (
                                self._get_visible_branch_names()
                                if hasattr(self, "_get_visible_branch_names")
                                else (getattr(self, "branch_name", "default"),)
                            )
                            prior_arrs = {}
                            for bn_co in reversed(vis_bns):
                                try:
                                    ps_co = tu_holder.get_input_periods(bn_co)
                                except Exception:
                                    ps_co = ()
                                for p_co in ps_co:
                                    if p_co != period and p_co.start <= period.start:
                                        a_co = tu_holder.get_array(p_co, bn_co)
                                        if (
                                            a_co is not None
                                            and len(a_co) == self.tax_unit.count
                                        ):
                                            prior_arrs[p_co] = np.asarray(
                                                a_co, dtype=ny_req_v.dtype
                                            )
                            if prior_arrs:
                                co_mask = np.zeros(self.tax_unit.count, dtype=bool)
                                co_val = np.full(
                                    self.tax_unit.count,
                                    ny_req_v.default_value,
                                    dtype=ny_req_v.dtype,
                                )
                                for p_co in sorted(
                                    prior_arrs,
                                    key=lambda p: _ny_latest_key(p, _NY_YEAR),
                                ):
                                    m_co = _tax_unit_explicit_input_mask(
                                        self.tax_unit, variable_name, p_co
                                    )
                                    if m_co.any():
                                        co_mask |= m_co
                                        co_val = np.where(
                                            m_co, prior_arrs[p_co], co_val
                                        )
                                if co_mask.any():
                                    defined_for_co = getattr(
                                        ny_req_v, "defined_for", None
                                    )
                                    if defined_for_co is not None:
                                        elig_co = (
                                            self.calculate(
                                                defined_for_co,
                                                period,
                                                map_to=ny_req_v.entity.key,
                                            )
                                            > 0
                                        )
                                        co_val = np.where(
                                            elig_co, co_val, ny_req_v.default_value
                                        )
                                    merged_co = (
                                        np.where(
                                            explicit_req,
                                            np.asarray(result, dtype=ny_req_v.dtype),
                                            co_val,
                                        )
                                        if explicit_req.any()
                                        else co_val
                                    )
                                    resolved = np.array(
                                        merged_co, dtype=ny_req_v.dtype, copy=True
                                    )
                                    resolved.setflags(write=False)
                                    fc = getattr(self, "_fast_cache", None)
                                    if isinstance(fc, dict):
                                        fc[(variable_name, period)] = resolved
                                    return resolved
                if not explicit_req.all() and (
                    variable_name != "separate_filer_itemizes"
                    or ny_req_has_formula
                    or ny_req_has_calc_out
                ):
                    resolve_key = (id(self), variable_name, period)
                    in_resolve = _in_ny_req_resolve.get()
                    if resolve_key not in in_resolve:
                        formula = ny_req_v.get_formula(period)
                        has_formula = bool(
                            formula is not None or ny_req_v.adds or ny_req_v.subtracts
                        )
                        if (
                            has_formula
                            or ny_req_has_calc_out
                            or variable_name
                            == "ny_elects_tuition_credit_when_itemizing"
                        ):
                            tok = _in_ny_req_resolve.set(in_resolve | {resolve_key})
                            try:
                                if has_formula:
                                    computed_req = self._run_formula(
                                        ny_req_v, self.tax_unit, period
                                    )
                                elif ny_req_has_calc_out:
                                    computed_req = ny_req_v.calculate_output(
                                        self, variable_name, period
                                    )
                                else:
                                    computed_req = None
                                if computed_req is None:
                                    import numpy as np

                                    computed_req = np.full(
                                        self.tax_unit.count,
                                        ny_req_v.default_value,
                                        dtype=ny_req_v.dtype,
                                    )
                                elif hasattr(self, "_cast_formula_result"):
                                    computed_req = self._cast_formula_result(
                                        computed_req, ny_req_v
                                    )
                                defined_for = getattr(ny_req_v, "defined_for", None)
                                if defined_for is not None:
                                    import numpy as np

                                    elig = (
                                        self.calculate(
                                            defined_for,
                                            period,
                                            map_to=ny_req_v.entity.key,
                                        )
                                        > 0
                                    )
                                    computed_req = np.where(
                                        elig, computed_req, ny_req_v.default_value
                                    )
                            finally:
                                _in_ny_req_resolve.reset(tok)
                            import numpy as np

                            resolved = np.where(explicit_req, result, computed_req)
                            resolved = np.array(
                                resolved, dtype=ny_req_v.dtype, copy=True
                            )
                            resolved.setflags(write=False)
                            fc = getattr(self, "_fast_cache", None)
                            if isinstance(fc, dict):
                                fc[(variable_name, period)] = resolved
                            return resolved
        return result

    _calculate_with_sparse_initial_flags._resolves_ltss_sparse_initial_flags = True
    CoreSimulation._calculate = _calculate_with_sparse_initial_flags


_install_sparse_initial_flag_hook()


def _invalidate_ltss_computed_dependents(simulation, variable_name, p_obj, deps):
    """Invalidate cached computed LTSS values overlapping p_obj while preserving explicit inputs."""
    if getattr(simulation, "parent_branch", None) is not None:
        simulation._drop_values_that_may_depend_on(variable_name, p_obj)
    branch = simulation.branch_name
    _fast_cache = getattr(simulation, "_fast_cache", None)
    user_input_keys = getattr(simulation, "_user_input_keys", None)

    def _delete_periods_preserving_inputs(holder_obj, var_key, to_del, inputs_set):
        if not to_del:
            return
        stores_ui = getattr(holder_obj, "_stores_user_input", None)
        mem_st = getattr(holder_obj, "_memory_storage", None)
        disk_st = getattr(holder_obj, "_disk_storage", None)

        def _branch_owns_period(inp_p):
            return (mem_st is not None and mem_st.has(inp_p, branch)) or (
                disk_st is not None and disk_st.has(inp_p, branch)
            )

        def _read_exact_branch_user_input(inp_p):
            if callable(stores_ui):
                for loc, st_obj in (("memory", mem_st), ("disk", disk_st)):
                    if (
                        st_obj is not None
                        and st_obj.has(inp_p, branch)
                        and stores_ui(inp_p, branch, storage_name=loc)
                    ):
                        val = st_obj.get(inp_p, branch)
                        if val is not None:
                            return val
                return None
            for st_obj in (mem_st, disk_st):
                if (
                    st_obj is not None
                    and st_obj.has(inp_p, branch)
                    and not st_obj.is_derived(inp_p, branch)
                ):
                    val = st_obj.get(inp_p, branch)
                    if val is not None:
                        return val
            return None

        def _read_exact_branch_raw(inp_p):
            for st_obj in (mem_st, disk_st):
                if (
                    st_obj is not None
                    and st_obj.has(inp_p, branch)
                    and not st_obj.is_derived(inp_p, branch)
                ):
                    val = st_obj.get(inp_p, branch)
                    if val is not None:
                        return val
            return None

        saved_inputs = {}
        saved_raw_caches = {}
        for inp_p in inputs_set:
            if not _branch_owns_period(inp_p):
                continue
            if not any(
                inp_p.start <= td.stop and td.start <= inp_p.stop for td in to_del
            ):
                continue
            is_user_input = (
                (var_key, branch, inp_p) in user_input_keys
                if isinstance(user_input_keys, set)
                else True
            )
            if is_user_input:
                arr = _read_exact_branch_user_input(inp_p)
                if arr is not None:
                    saved_inputs[inp_p] = arr.copy()
                else:
                    raw_arr = _read_exact_branch_raw(inp_p)
                    if raw_arr is not None:
                        saved_raw_caches[inp_p] = raw_arr.copy()
            else:
                arr = _read_exact_branch_raw(inp_p)
                if arr is not None:
                    saved_raw_caches[inp_p] = arr.copy()
        anc_branches = []
        _pb_del = getattr(simulation, "parent_branch", None)
        while _pb_del is not None:
            _pbn_del = getattr(_pb_del, "branch_name", None)
            if _pbn_del and _pbn_del != branch and _pbn_del not in anc_branches:
                anc_branches.append(_pbn_del)
            _pb_del = getattr(_pb_del, "parent_branch", None)
        if branch != "default" and "default" not in anc_branches:
            anc_branches.append("default")
        from policyengine_core import periods as _pe_del

        for kp in to_del:
            holder_obj.delete_arrays(kp, branch_name=branch)
            for _abn in anc_branches:
                if kp in holder_obj.get_input_periods(branch_name=_abn):
                    continue
                if mem_st is not None and mem_st.has(kp, _abn):
                    _p_ex = (
                        _pe_del.period(_pe_del.ETERNITY)
                        if getattr(mem_st, "is_eternal", False)
                        else _pe_del.period(kp)
                    )
                    _is_ui_m = callable(stores_ui) and stores_ui(
                        kp, _abn, storage_name="memory"
                    )
                    if not _is_ui_m and mem_st.is_derived(kp, _abn):
                        mem_st._arrays.pop(f"{_abn}:{_p_ex}", None)
                        for _fn_n in (
                            "_stop_sharing_dropped_keys",
                            "_unmark_dropped_keys",
                            "_forget_dropped_numbers",
                        ):
                            _fn = getattr(mem_st, _fn_n, None)
                            if callable(_fn):
                                _fn()
                if disk_st is not None and disk_st.has(kp, _abn):
                    _p_ex = (
                        _pe_del.period(_pe_del.ETERNITY)
                        if getattr(disk_st, "is_eternal", False)
                        else _pe_del.period(kp)
                    )
                    _is_ui_d = callable(stores_ui) and stores_ui(
                        kp, _abn, storage_name="disk"
                    )
                    if not _is_ui_d and disk_st.is_derived(kp, _abn):
                        disk_st._files.pop(f"{_abn}_{_p_ex}", None)
                        _fn_d = getattr(disk_st, "_forget_dropped_keys", None)
                        if callable(_fn_d):
                            _fn_d()
            if _fast_cache is not None:
                _fast_cache.pop((var_key, kp), None)
        for inp_p, inp_arr in saved_inputs.items():
            if not _branch_owns_period(inp_p):
                _tok_rest = _IN_CSRA_BUILD.set(True)
                try:
                    holder_obj.set_input(inp_p, inp_arr, branch_name=branch)
                finally:
                    _IN_CSRA_BUILD.reset(_tok_rest)
        for inp_p, cache_arr in saved_raw_caches.items():
            if not _branch_owns_period(inp_p):
                holder_obj.put_in_cache(cache_arr, inp_p, branch)

    # Also clear carried-over non-input arrays for later months on variable_name
    # itself (e.g., setting July home_market_value after August was cached from June),
    # while preserving explicit future monthly inputs enclosed by cached annual sums.
    self_h = simulation.get_holder(variable_name)
    is_eternal_trigger = (
        self_h is not None
        and getattr(self_h.variable, "definition_period", None) == "eternity"
    )
    if self_h is not None and not is_eternal_trigger:
        self_inputs = set(self_h.get_input_periods(branch_name=branch))
        is_sparse_flag = variable_name in _INITIAL_DEFAULT_FLAG_MARKERS
        if _fast_cache is not None:
            for k in [
                ck
                for ck in list(_fast_cache.keys())
                if ck[0] == variable_name
                and (is_sparse_flag or ck[1] not in self_inputs)
                and ck[1].start >= p_obj.start
            ]:
                _fast_cache.pop(k, None)
        self_to_delete = [
            p_k
            for p_k in list(self_h.get_known_periods(branch_name=branch))
            if p_k not in self_inputs and p_k.start >= p_obj.start
        ]
        _delete_periods_preserving_inputs(
            self_h, variable_name, self_to_delete, self_inputs
        )
    tbs_vars_inv = simulation.tax_benefit_system.variables
    for dep in deps:
        if dep == variable_name:
            continue
        dep_var = tbs_vars_inv.get(dep)
        if dep_var is None:
            continue
        dep_pop = simulation.populations.get(dep_var.entity.key)
        if dep_pop is None:
            continue
        dep_h = getattr(dep_pop, "_holders", {}).get(dep)
        if dep_h is None:
            continue
        mem_s = getattr(dep_h, "_memory_storage", None)
        disk_s = getattr(dep_h, "_disk_storage", None)
        if not (
            getattr(mem_s, "_arrays", None)
            or getattr(disk_s, "_files", None)
            or getattr(disk_s, "_data", None)
        ):
            continue
        input_periods = set(dep_h.get_input_periods(branch_name=branch))
        is_dep_sparse_flag = (
            dep in _INITIAL_DEFAULT_FLAG_MARKERS or dep == "medicaid_ltss_csra"
        )
        if _fast_cache is not None:
            fc_keys = [
                k
                for k in list(_fast_cache.keys())
                if k[0] == dep
                and (is_dep_sparse_flag or k[1] not in input_periods)
                and (
                    is_eternal_trigger
                    or (k[1].start <= p_obj.stop and p_obj.start <= k[1].stop)
                    or k[1].start >= p_obj.start
                )
            ]
            for k in fc_keys:
                _fast_cache.pop(k, None)
        if (
            getattr(dep_h.variable, "definition_period", None) == "eternity"
            and input_periods
        ):
            continue
        to_delete = [
            kp
            for kp in list(dep_h.get_known_periods())
            if kp not in input_periods
            and (
                is_eternal_trigger
                or (kp.start <= p_obj.stop and p_obj.start <= kp.stop)
                or kp.start >= p_obj.start
            )
        ]
        _delete_periods_preserving_inputs(dep_h, dep, to_delete, input_periods)


def _download_or_explain(dataset_str, download):
    """Name the unresolved dataset URI instead of re-raising a Hub exception.

    A build id that is not published yet, a renamed repository and an offline
    cache miss all surface from ``huggingface_hub`` as transport-level errors
    that never mention which dataset the model was asked for.
    """
    from huggingface_hub.errors import HfHubHTTPError, LocalEntryNotFoundError

    try:
        return download()
    except (HfHubHTTPError, LocalEntryNotFoundError) as error:
        raise FileNotFoundError(
            f"Could not resolve the dataset {dataset_str!r}: {error}. "
            "Check that the build id in the URI is published, or pass a "
            "dataset= argument that is."
        ) from error


def _resolve_dataset_path(dataset_str):
    """Resolve a dataset string to a local file path, downloading if needed."""
    if dataset_str.startswith("hf://datasets/"):
        # Hugging Face *dataset* repos (e.g. Microcosm). `download_huggingface_dataset`
        # assumes a model repo, so resolve dataset repos directly. URL form:
        # hf://datasets/<owner>/<repo>/<path/to/file>[@<revision>]
        from huggingface_hub import hf_hub_download

        remainder = dataset_str[len("hf://datasets/") :]
        owner, repo, *file_parts = remainder.split("/")
        repo_filename = "/".join(file_parts)
        version = None
        if "@" in repo_filename:
            repo_filename, version = repo_filename.rsplit("@", 1)
        return _download_or_explain(
            dataset_str,
            lambda: hf_hub_download(
                repo_id=f"{owner}/{repo}",
                filename=repo_filename,
                repo_type="dataset",
                revision=version,
            ),
        )
    if "hf://" in dataset_str:
        from policyengine_core.tools.hugging_face import (
            parse_hf_url,
            download_huggingface_dataset,
        )

        owner, repo, filename, version = parse_hf_url(dataset_str)
        return _download_or_explain(
            dataset_str,
            lambda: download_huggingface_dataset(
                repo=f"{owner}/{repo}",
                repo_filename=filename,
                version=version,
            ),
        )
    elif Path(dataset_str).exists():
        return dataset_str
    else:
        raise FileNotFoundError(f"Dataset file not found: {dataset_str}")


def _file_sha256(file_path):
    digest = hashlib.sha256()
    with open(file_path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


@lru_cache(maxsize=None)
def _checked_default_dataset_digest(file_path, size, mtime_ns):
    """Digest the resolved default build once per process.

    The certified build is ~830 MB, so a per-construction digest would add
    about a third of a second to every default `Microsimulation`. Key the
    digest on the resolved path together with its size and modification time,
    so a replaced or re-downloaded cache entry is digested again rather than
    inheriting the previous file's verdict.
    """
    return _file_sha256(file_path)


def _verify_default_dataset(file_path):
    """Reject a default build whose bytes are not the certified ones."""
    stat = Path(file_path).stat()
    actual = _checked_default_dataset_digest(
        str(file_path), stat.st_size, stat.st_mtime_ns
    )
    if actual != DEFAULT_DATASET_SHA256:
        raise ValueError(
            f"The default dataset {DEFAULT_DATASET} resolved to {file_path}, "
            f"whose content is not the certified build: expected sha256 "
            f"{DEFAULT_DATASET_SHA256}, got {actual}. The build id in the "
            "default URI points at different bytes than this model version "
            "was certified against; upgrade policyengine-us, or pass an "
            "explicit dataset= argument to use that artifact deliberately."
        )


def _is_hdfstore_format(file_path):
    """Check if an HDF5 file uses entity-level HDFStore format.

    Entity-level files have top-level keys like 'person', 'household', etc.
    Variable-centric h5py files have variable names as top-level keys.
    """
    import pandas as pd

    entity_names = set(US_ENTITIES)
    try:
        with pd.HDFStore(file_path, mode="r") as store:
            keys = {k.strip("/").split("/")[0] for k in store.keys()}
            return bool(entity_names & keys)
    except (OSError, IOError, KeyError, ValueError):
        return False


class Microsimulation(
    ScoringOnlyUpratingCheck,
    TobCalculationMixin,
    SPMSimulationMixin,
    PerCapitaReformMixin,
    CoreMicrosimulation,
):
    """
    A microsimulation of the tax-benefit system for the United States,
    defined against the base microsimulation class in the -core package.

    This simulation contains society-wide representative microdata, and is
    thus suitable for society-level impacts.

    Args:
        start_instant(str: ISO date format YYYY-MM-DD): Optional; The first
        date checked when deciding which structural reforms apply; defaults
        to 2024-01-01. Most structural reforms are checked on January 1 of
        ten consecutive years from this date, and some only on this date, so
        set it when a reform's parameter turns on outside those dates.
        dataset_end_year(int | None): Optional; The final year to create when
        automatically extending an entity-level single-year dataset. Defaults
        to the last year of the shipped ``gov.bls.cpi.cpi_u`` file. If a
        reform makes an uprating index zero in that year and nonzero later,
        storage can continue through recovery, at most ten years on, so
        later years uprate from a nonzero year. The extension checks each
        added year for more recoveries within the same ten-year limit.
        An undefined index or a finite zero that cannot recover within the
        limit stops added storage only for the columns aged on that index.
        Added years store population identifiers, memberships and roles with
        their base-year values. They age inputs and constructor sources as
        requested years do, including pre-response aggregates, legacy Social
        Security components without a reported twin, and ``state_code_str``
        when a state code was not supplied. Other formula columns, such as
        ``rent``, are left to their formulas. This option applies only to the
        default dataset, entity-level HDFStore paths, and USSingleYearDataset
        instances.
    """

    default_tax_benefit_system = CountryTaxBenefitSystem
    default_tax_benefit_system_instance = system
    default_dataset = DEFAULT_DATASET
    default_role = "member"
    default_calculation_period = _DEFAULT_TIME_PERIOD
    # Microdata stays in its base year: core labels a dataset without its own
    # year with the default input period, and values are not uprated for it.
    default_input_period = _DEFAULT_TIME_PERIOD

    def __init__(self, *args, **kwargs):
        self._ltss_ever_computed = False
        self._ltss_has_any_input = False
        start_instant: Annotated[str, "ISO date format YYYY-MM-DD"] = kwargs.pop(
            "start_instant", DEFAULT_START_DATE
        )
        dataset_end_year: int | None = kwargs.pop("dataset_end_year", None)
        spm = kwargs.pop("spm", None)
        system_supplied = _supplies_system(args, kwargs)
        args, kwargs = self._prepare_spm_system(args, kwargs, spm, start_instant)
        if system_supplied:
            refuse_supplied_instance_writes(kwargs["tax_benefit_system"])
        if system_supplied:
            refresh_stale_per_capita_series(kwargs["tax_benefit_system"])

        def extend(single):
            """Age ``single`` on the system this simulation runs on."""
            from policyengine_us.data.economic_assumptions import (
                extend_single_year_dataset,
            )

            return extend_single_year_dataset(
                single,
                end_year=dataset_end_year,
                system=dataset_extension_system(
                    kwargs["tax_benefit_system"],
                    kwargs.get("reform"),
                    system_supplied,
                    start_instant,
                ),
            )

        dataset = kwargs.get("dataset")
        # Only the build this model version chose for itself is content-checked
        # below; a caller-supplied dataset= is the caller's own artifact.
        uses_country_default = dataset is None
        if dataset is None:
            # Route the class default through the same interception below as an
            # explicit dataset, so an entity-level (HDFStore) default such as
            # Microcosm is loaded via USSingleYearDataset rather than core's
            # variable-centric loader.
            dataset = self.default_dataset
            kwargs["dataset"] = dataset

        # Dataset interception for entity-level HDFStore format.
        #
        # USSingleYearDataset and USMultiYearDataset duck-type the
        # policyengine-core Dataset interface (load(), data_format,
        # time_period, name) so that core's build_from_dataset() can
        # consume them.  Long-term, core should natively support
        # entity-level datasets, making this interception unnecessary.
        if dataset is not None and isinstance(dataset, str):
            local_path = _resolve_dataset_path(dataset)
            if uses_country_default and dataset == DEFAULT_DATASET:
                # A subclass may point `default_dataset` elsewhere; only the
                # shipped default is certified by DEFAULT_DATASET_SHA256.
                _verify_default_dataset(local_path)
            if _is_hdfstore_format(local_path):
                kwargs["dataset"] = extend(USSingleYearDataset(file_path=local_path))
            elif dataset_end_year is not None:
                raise ValueError(
                    "dataset_end_year applies only to entity-level "
                    "single-year datasets."
                )
        elif isinstance(dataset, USSingleYearDataset):
            kwargs["dataset"] = extend(dataset)
        elif dataset_end_year is not None:
            raise ValueError(
                "dataset_end_year applies only to entity-level single-year datasets."
            )
        # USMultiYearDataset instances are already extended and pass
        # through to core unchanged.

        replay_before = _series_before_core_replay(
            kwargs["tax_benefit_system"], kwargs.get("reform"), system_supplied
        )
        super().__init__(*args, **kwargs)
        _refuse_series_written_in_core_replay(self.tax_benefit_system, replay_before)

        reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters, start_instant
        )
        if reform is not None:
            self.apply_reform(reform)
        if system_supplied:
            # A supplied core ``Reform`` instance was built, and has any reform
            # passed with it applied, by core code that rebuilds no series, so
            # check them here: years with no stored input uprate on them.
            refresh_stale_per_capita_series(self.tax_benefit_system)

        migrate_social_security_inputs(self)
        _move_inputs_to_pre_response_variables(self)
        # Geography backfill for datasets or situations with state_code_str.
        _backfill_state_code_from_str(self)
        _sync_input_variables(self)
        _rebuild_baseline_branch(self)
        _fill_ltci_reformed_missing_rows(self, super().set_input)
        self._ltss_init_done = True

    def set_input(self, variable_name, period, value):
        if _is_ignored_ltss_set_input(self, variable_name, period):
            super().set_input(variable_name, period, value)
            return
        _check_ltci_uprating_before_writing(self, variable_name)
        _ny_prov_vars = (
            "spouse_separate_adjusted_gross_income",
            "spouse_separate_tax_unit_size",
            "ny_tax_unit_is_required_to_file",
        )
        _ny_sim_was_recorded = True
        if (
            variable_name in _ny_prov_vars
            and period is not None
            and (
                getattr(self, "_ltss_init_done", False)
                or getattr(self, "parent_branch", None) is not None
            )
        ):
            try:
                from policyengine_core import periods as _pe_ny_s

                _h_ny_s = self.get_holder(variable_name)
                if _h_ny_s is not None and not getattr(
                    _h_ny_s.variable, "is_neutralized", False
                ):
                    _p_ny_s = _pe_ny_s.period(period)
                    _rec_ny_s = getattr(_h_ny_s, "_ltss_set_inputs", None) or ()
                    _ny_sim_was_recorded = (self.branch_name, _p_ny_s) in _rec_ny_s
            except Exception:
                pass
        _is_noop_s = _is_noop_ltss_sim_set_input(self, variable_name, period, value)
        if not _ltci_set_input_per_person(
            self, super().set_input, variable_name, period, value
        ):
            super().set_input(variable_name, period, value)
        if _is_noop_s:
            return
        if getattr(self, "_ltss_init_done", False) or (
            getattr(self, "parent_branch", None) is not None
        ):
            from policyengine_core import periods as pe_periods

            try:
                holder = self.get_holder(variable_name)
                if holder is not None:
                    rec = getattr(holder, "_ltss_set_inputs", None)
                    holder._ltss_set_inputs = (
                        frozenset(rec) if rec is not None else frozenset()
                    ) | {(self.branch_name, pe_periods.period(period))}
            except Exception:
                pass
            if not _ny_sim_was_recorded:
                try:
                    self.drop_computed_arrays()
                except Exception:
                    pass
        _sync_ltss_set_input(self, super().set_input, variable_name, period, value)
        _after_ltss_set_input(self, super().set_input, variable_name, period)


def _install_ltss_core_delete_hook():
    from functools import wraps
    from policyengine_core.holders import Holder

    orig_put_in_cache = Holder.put_in_cache
    if not getattr(orig_put_in_cache, "_tracks_ltss_sep_computed", False):

        @wraps(orig_put_in_cache)
        def _put_in_cache_tracking_ltss_sep(
            holder, value, period, branch_name="default", derived=False
        ):
            v_name = holder.variable.name
            if "medicaid_ltss" in v_name and not v_name.endswith("_explicit_marker"):
                sim = getattr(holder, "simulation", None)
                if sim is not None:
                    if derived:
                        sim._ltss_ever_computed = True
                    else:
                        sim._ltss_has_any_input = True
            return orig_put_in_cache(
                holder, value, period, branch_name=branch_name, derived=derived
            )

        _put_in_cache_tracking_ltss_sep._tracks_ltss_sep_computed = True
        Holder.put_in_cache = _put_in_cache_tracking_ltss_sep

    orig_holder_set = Holder._set
    if not getattr(orig_holder_set, "_tracks_ltss_sep_computed", False):

        @wraps(orig_holder_set)
        def _holder_set_tracking_ltss_sep(holder, *args, **kwargs):
            v_name = holder.variable.name
            if "medicaid_ltss" in v_name and not v_name.endswith("_explicit_marker"):
                sim = getattr(holder, "simulation", None)
                if sim is not None:
                    derived = kwargs.get("derived", False)
                    if not derived and len(args) >= 4:
                        derived = bool(args[3])
                    if derived:
                        sim._ltss_ever_computed = True
                    else:
                        sim._ltss_has_any_input = True
            return orig_holder_set(holder, *args, **kwargs)

        _holder_set_tracking_ltss_sep._tracks_ltss_sep_computed = True
        Holder._set = _holder_set_tracking_ltss_sep

    orig_get_branch = CoreSimulation.get_branch
    if not getattr(orig_get_branch, "_copies_ltss_sep_flags", False):

        @wraps(orig_get_branch)
        def _get_branch_copying_ltss_sep(self, *args, **kwargs):
            br = orig_get_branch(self, *args, **kwargs)
            if hasattr(self, "_ltss_ever_computed"):
                br._ltss_ever_computed = bool(
                    getattr(br, "_ltss_ever_computed", False)
                    or self._ltss_ever_computed
                )
            if hasattr(self, "_ltss_has_any_input"):
                br._ltss_has_any_input = bool(
                    getattr(br, "_ltss_has_any_input", False)
                    or self._ltss_has_any_input
                )
            return br

        _get_branch_copying_ltss_sep._copies_ltss_sep_flags = True
        CoreSimulation.get_branch = _get_branch_copying_ltss_sep

    orig_set = CoreSimulation.set_input
    if not getattr(orig_set, "_syncs_ltss_marital_sep", False):

        @wraps(orig_set)
        def _set_input_with_ltss_sync(self, variable_name, period, value):
            _is_ignored = _is_ignored_ltss_set_input(self, variable_name, period)
            _is_noop = (not _is_ignored) and _is_noop_ltss_sim_set_input(
                self, variable_name, period, value
            )
            # A flat dataset or variable map may load the explicit mask
            # before the padded ages. Only live writes replace that mask.
            saved_masks = {}
            if variable_name == "monthly_age" and _IN_CSRA_BUILD.get():
                import numpy as np
                from policyengine_core import periods

                marker = _LTSS_EXPLICIT_MARKER_MAP[variable_name]
                if marker in self.tax_benefit_system.variables:
                    p_obj = periods.period(period)
                    if (
                        p_obj.unit == periods.DAY
                        and p_obj.size == 1
                        and p_obj.start.day == 1
                    ):
                        p_obj = p_obj.first_month
                    check_periods = (
                        p_obj.get_subperiods(periods.MONTH)
                        if (
                            p_obj.unit == periods.YEAR
                            or (p_obj.unit == periods.MONTH and p_obj.size > 1)
                        )
                        else [p_obj]
                    )
                    for check_p in check_periods:
                        mask = self._get_recorded_input_array(marker, check_p)
                        if mask is not None:
                            saved_masks[check_p] = np.array(mask, copy=True)
            result = orig_set(self, variable_name, period, value)
            if not _is_ignored and not _is_noop:
                _sync_ltss_marital_separation_set_input(
                    self, variable_name, period, value, raw_set_input=orig_set
                )
                for saved_p, saved_mask in saved_masks.items():
                    orig_set(self, marker, saved_p, saved_mask)
            return result

        _set_input_with_ltss_sync._syncs_ltss_marital_sep = True
        CoreSimulation.set_input = _set_input_with_ltss_sync

    orig_del = CoreSimulation.delete_arrays
    if not getattr(orig_del, "_invalidates_ltss_dependents", False):

        @wraps(orig_del)
        def _delete_arrays_with_ltss_sync(self, variable, period=None):
            result = orig_del(self, variable, period)
            _sync_ltss_marital_separation_delete_arrays(self, variable, period)
            return result

        _delete_arrays_with_ltss_sync._invalidates_ltss_dependents = True
        CoreSimulation.delete_arrays = _delete_arrays_with_ltss_sync

    orig_calc = CoreSimulation._calculate
    if not getattr(orig_calc, "_resolves_ltss_sparse_marital_sep", False):

        @wraps(orig_calc)
        def _calculate_with_ltss_sparse_marital_sep(self, variable_name, period=None):
            result = orig_calc(self, variable_name, period)
            if (
                variable_name != "medicaid_ltss_is_month_of_marital_separation"
                or period is None
                or str(getattr(period, "unit", "")) != "month"
                or "medicaid_ltss_marital_separation_explicit_marker"
                not in self.tax_benefit_system.variables
            ):
                return result
            var_obj = self.tax_benefit_system.variables.get(variable_name)
            if (
                var_obj is None
                or getattr(var_obj, "is_neutralized", False)
                or getattr(var_obj, "is_deleted", False)
            ):
                return result
            try:
                ab = self.tax_benefit_system.parameters(period).gov.abolitions
                if variable_name in ab and bool(ab[variable_name]):
                    return result
            except Exception:
                pass
            base_var = system.variables.get(variable_name)
            defined_for_mask = None
            if base_var is not None:
                var_end = getattr(var_obj, "end", None)
                if var_end is not None and period.start.date > var_end:
                    import numpy as np

                    def_val = bool(getattr(var_obj, "default_value", False))
                    exp_res = np.full(np.asarray(result).shape, def_val, dtype=bool)
                    exp_res.setflags(write=False)
                    fc = getattr(self, "_fast_cache", None)
                    if isinstance(fc, dict) and (variable_name, period) in fc:
                        fc[(variable_name, period)] = exp_res
                    return exp_res
                if getattr(var_obj, "adds", None) != getattr(
                    base_var, "adds", None
                ) or getattr(var_obj, "subtracts", None) != getattr(
                    base_var, "subtracts", None
                ):
                    return result
                v_fn = var_obj.get_formula(period)
                b_fn = base_var.get_formula(period)
                if v_fn is not b_fn and (
                    v_fn is None
                    or b_fn is None
                    or getattr(v_fn, "__code__", None)
                    != getattr(b_fn, "__code__", None)
                ):
                    return result
            import numpy as np

            bn = getattr(self, "branch_name", "default")
            mk_h = self.get_holder("medicaid_ltss_marital_separation_explicit_marker")
            if mk_h is None or not mk_h.get_input_periods(branch_name=bn):
                return result
            exp_mask = np.asarray(
                self.calculate(
                    "medicaid_ltss_marital_separation_explicit_marker", period
                ),
                dtype=bool,
            )
            if np.all(exp_mask):
                return result
            # Only evaluate `defined_for` when omitted rows actually need fallback.
            defined_for = getattr(var_obj, "defined_for", None)
            if defined_for is not None:
                defined_for_mask = np.asarray(
                    self.calculate(defined_for, period, map_to=var_obj.entity.key) > 0,
                    dtype=bool,
                )
            # Mixed sparse batch: omitted rows default to institutional admission month,
            # applying any active `defined_for` mask to omitted rows while preserving
            # Core's direct-input precedence on explicit rows.
            fallback = np.asarray(
                self.calculate(
                    "medicaid_ltss_is_month_of_institutional_admission", period
                ),
                dtype=bool,
            )
            if defined_for_mask is not None:
                fallback = np.where(
                    defined_for_mask,
                    fallback,
                    bool(getattr(var_obj, "default_value", False)),
                )
            resolved = np.where(exp_mask, np.asarray(result, dtype=bool), fallback)
            resolved.setflags(write=False)
            fc = getattr(self, "_fast_cache", None)
            if isinstance(fc, dict) and (variable_name, period) in fc:
                fc[(variable_name, period)] = resolved
            return resolved

        _calculate_with_ltss_sparse_marital_sep._resolves_ltss_sparse_marital_sep = True
        CoreSimulation._calculate = _calculate_with_ltss_sparse_marital_sep


_install_ltss_core_delete_hook()


def _is_us_system(system):
    """Whether ``system`` is this package's system or a core ``Reform`` of one."""
    while isinstance(system, CoreReform):
        system = system.baseline
    return isinstance(system, CountryTaxBenefitSystem)


def _install_scoring_only_uprating_check():
    """Check ``uprating`` on core's own simulation classes too.

    Core's ``SimulationBuilder`` (which the YAML test runner uses), its
    ``Simulation`` and ``Microsimulation`` and ``IndividualSim`` calculate a
    US system, or a core ``Reform`` of one, without
    ``ScoringOnlyUpratingCheck``. This runs the same check for them, and
    skips this package's classes, which run it already. Installed after the
    package's other ``_calculate`` patches, so it runs before them.
    """
    original = CoreSimulation._calculate
    if getattr(original, "_checks_scoring_only_uprating", False):
        return

    @wraps(original)
    def _calculate(self, variable_name, *args, **kwargs):
        if not isinstance(self, ScoringOnlyUpratingCheck):
            policy = self.tax_benefit_system
            uprating = getattr(policy.variables.get(variable_name), "uprating", None)
            # Most variables have no uprating: test the system only for one
            # that does, since this runs on every fresh calculation.
            if isinstance(uprating, str) and uprating and _is_us_system(policy):
                _check_calculated_uprating(policy, variable_name)
        return original(self, variable_name, *args, **kwargs)

    _calculate._checks_scoring_only_uprating = True
    CoreSimulation._calculate = _calculate


_install_scoring_only_uprating_check()


class IndividualSim(CoreIndividualSim):  # Deprecated
    tax_benefit_system = CountryTaxBenefitSystem
    entities = {entity.key: entity for entity in entities}
    default_dataset = DEFAULT_DATASET
    default_roles = dict(
        tax_unit="member",
        spm_unit="member",
        household="member",
        family="member",
    )
    required_entities = [
        "tax_unit",
        "spm_unit",
        "household",
        "family",
    ]
