import hashlib
from contextvars import ContextVar
from copy import deepcopy
from dataclasses import dataclass
from functools import lru_cache, wraps
from pathlib import Path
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
from policyengine_us.variables.household.demographic.geographic.state.in_state import (
    create_50_state_variables,
)
from policyengine_us.variables.household.demographic.geographic.state_code import (
    StateCode,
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
from .tools.marital_units import infer_missing_marital_units
from .tools.tob import TobCalculationMixin
from .tools.period_branch import delete_input_values
from .tools.social_security_inputs import (
    install_social_security_input_compatibility,
    migrate_social_security_inputs,
)
from .tools.section_911 import validate_section_911_batch_inputs
from .tools.unemployment_compensation_inputs import install_start_month_validation
from .tools.per_capita_uprating import (
    add_per_capita_parameters_for_parameter_uprating,
    add_per_capita_uprating,
    derived_per_capita_series,
    detached_copy,
    is_national_total_path,
    per_capita_nodes_unchanged,
    remove_per_capita_series,
    restore_child_order,
    restore_per_capita_series,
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
    SPMSimulationMixin,
    bind_private_entities,
    clone_spm_system,
    create_spm_provider,
    plain_policy_copy,
)

install_social_security_input_compatibility()
install_start_month_validation()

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


_PENDING_LTCI_MULTIDIM = ContextVar("_pe_us_pending_ltci_multidim", default=None)


def _install_ltci_multidim_hook():
    from policyengine_core.simulations.simulation_builder import SimulationBuilder

    orig_build = SimulationBuilder.build_from_entities
    if not getattr(orig_build, "_clears_ltci_multidim", False):

        @wraps(orig_build)
        def wrapped_build_from_entities(self, *args, **kwargs):
            try:
                return orig_build(self, *args, **kwargs)
            finally:
                _PENDING_LTCI_MULTIDIM.set(None)

        wrapped_build_from_entities._clears_ltci_multidim = True
        SimulationBuilder.build_from_entities = wrapped_build_from_entities

    orig_expand = SimulationBuilder.expand_axes
    if getattr(orig_expand, "_reconciles_ltci_multidim", False):
        return

    @wraps(orig_expand)
    def wrapped_expand_axes(self, *args, **kwargs):
        pending_payload = _PENDING_LTCI_MULTIDIM.get()
        if pending_payload is None:
            return orig_expand(self, *args, **kwargs)
        _PENDING_LTCI_MULTIDIM.set(None)
        expected_sig, pending = pending_payload
        result = orig_expand(self, *args, **kwargs)
        import numpy as np

        ltci_key = "medicaid_ltss_long_term_care_insurance_income"
        marker_key = "medicaid_ltss_ltci_explicit_input_marker"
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
        for entry in pending:
            if entry[0] == "cleanup_sentinel":
                sentinel_p = entry[1]
                if ltci_key in self.input_buffer:
                    self.input_buffer[ltci_key].pop(sentinel_p, None)
                    if not self.input_buffer[ltci_key]:
                        self.input_buffer.pop(ltci_key, None)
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
                if ax_cnt <= 1:
                    annual_vals = np.full(cell_count, float(ax_min), dtype=np.float64)
                else:
                    annual_vals = float(ax_min) + meshes[dim_i] * (
                        float(ax_max) - float(ax_min)
                    ) / float(ax_cnt - 1)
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
        return result

    wrapped_expand_axes._reconciles_ltci_multidim = True
    SimulationBuilder.expand_axes = wrapped_expand_axes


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
    auto_carry_over_input_variables = True
    basic_inputs = [
        "state_name",
        "employment_income",
        "age",
    ]
    modelled_policies = COUNTRY_DIR / "programs.yaml"

    def preprocess_situation(self, situation, default_period=None):
        _PENDING_LTCI_MULTIDIM.set(None)
        situation = infer_missing_marital_units(situation, default_period, self)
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
            ltci_year_periods = set()
            ltci_month_periods = set()

            def _expand_year_periods(p_obj_in):
                if p_obj_in.unit == "year" and p_obj_in.size == 1:
                    return [p_obj_in]
                if p_obj_in.unit == "year" and p_obj_in.size > 1:
                    return [
                        pe_periods.period(
                            f"year:{p_obj_in.start.year + i}-{p_obj_in.start.month:02d}"
                            if p_obj_in.start.month != 1
                            else str(p_obj_in.start.year + i)
                        )
                        for i in range(p_obj_in.size)
                    ]
                return []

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
                        p_obj = pe_periods.period(str(raw_p))
                        if p_obj.unit == "year" and p_obj.size >= 1:
                            for yp_sub in _expand_year_periods(p_obj):
                                ltci_year_periods.add(yp_sub)
                        elif p_obj.unit == "month" and p_obj.size == 1:
                            ltci_month_periods.add(p_obj)
                    except Exception:
                        pass
            if axes_list is not None:
                for dim in axes_list:
                    if not isinstance(dim, list):
                        continue
                    for ax in dim:
                        if isinstance(ax, dict) and ax.get("name") == ltci_key:
                            ax_p = ax.get("period") or default_period
                            if ax_p is not None:
                                try:
                                    p_obj = pe_periods.period(str(ax_p))
                                    if p_obj.unit == "year" and p_obj.size >= 1:
                                        for yp_sub in _expand_year_periods(p_obj):
                                            ltci_year_periods.add(yp_sub)
                                    elif p_obj.unit == "month" and p_obj.size == 1:
                                        ltci_month_periods.add(p_obj)
                                except Exception:
                                    pass

            def _year_months(yp_obj):
                fm = yp_obj.first_month
                return [fm.offset(i, "month") for i in range(12)]

            mixed_ltci_years = {
                yp
                for yp in ltci_year_periods
                if any(
                    yp.start <= mp.start and mp.stop <= yp.stop
                    for mp in ltci_month_periods
                )
            }
            if mixed_ltci_years and (
                ltci_set_input_name == "set_input_divide_by_period"
                or ltci_set_input is None
            ):
                person_keys_ltci = list(people.keys())
                # Track (person_index, year_period) pairs already swept by an
                # annual LTCI axis so static annual inputs for that same person
                # and year are dropped rather than expanded into 12 fixed
                # monthly inputs that would collide with the annual axis.
                annual_axis_targets = set()
                monthly_axes_by_person_year = {}
                if axes_list is not None:
                    for dim_i, dim in enumerate(axes_list):
                        if not isinstance(dim, list):
                            continue
                        for ax in dim:
                            if isinstance(ax, dict) and ax.get("name") == ltci_key:
                                ax_p_r = ax.get("period") or default_period
                                try:
                                    ax_p_o = pe_periods.period(str(ax_p_r))
                                except Exception:
                                    continue
                                ax_i = int(ax.get("index", 0))
                                if ax_p_o in mixed_ltci_years:
                                    annual_axis_targets.add((ax_i, ax_p_o))
                                elif ax_p_o.unit == "month" and ax_p_o.size == 1:
                                    for yp_m in mixed_ltci_years:
                                        if (
                                            yp_m.start <= ax_p_o.start
                                            and ax_p_o.stop <= yp_m.stop
                                        ):
                                            monthly_axes_by_person_year.setdefault(
                                                (ax_i, yp_m), []
                                            ).append((dim_i, ax_p_o, ax))
                static_extra_axes = {}
                pending_multidim = []
                ltci_sentinel_periods = set()
                for p_idx, (pid, p_data) in enumerate(people.items()):
                    if not isinstance(p_data, dict) or ltci_key not in p_data:
                        continue
                    raw_v = p_data[ltci_key]
                    if isinstance(raw_v, dict):
                        out_d = dict(raw_v)
                    elif raw_v is not None and default_period is not None:
                        out_d = {str(default_period): raw_v}
                    else:
                        continue
                    modified = False
                    # Split multi-year LTCI inputs (e.g. "year:2026:2": 24000)
                    # into 1-year or uncovered monthly entries using Core's
                    # exact remainder allocation whenever any covered year is
                    # mixed so Core does not drop this applicant's months when
                    # another applicant supplies a monthly axis.
                    multi_year_entries = []
                    for k_orig, v_orig in list(out_d.items()):
                        if v_orig is None:
                            continue
                        try:
                            po_orig = pe_periods.period(str(k_orig))
                        except Exception:
                            continue
                        if po_orig.unit == "year" and po_orig.size > 1:
                            multi_year_entries.append(
                                (po_orig.size, k_orig, po_orig, v_orig)
                            )
                    multi_year_entries.sort(key=lambda item: item[0])
                    for _, k_orig, po_orig, v_orig in multi_year_entries:
                        sub_yps = _expand_year_periods(po_orig)
                        if any(syp in mixed_ltci_years for syp in sub_yps):
                            out_d.pop(k_orig, None)
                            if ltci_set_input_name == "set_input_divide_by_period":
                                parsed_other = {}
                                for k_o, v_o in out_d.items():
                                    if v_o is None:
                                        continue
                                    try:
                                        parsed_other[pe_periods.period(str(k_o))] = (
                                            k_o,
                                            float(v_o),
                                        )
                                    except Exception:
                                        pass
                                all_ms = [
                                    po_orig.first_month.offset(i, "month")
                                    for i in range(12 * po_orig.size)
                                ]
                                covered_ms = set()
                                covered_sum = 0.0
                                explicit_sub_yps = set()
                                for syp in sub_yps:
                                    if syp in parsed_other:
                                        explicit_sub_yps.add(syp)
                                        covered_sum += parsed_other[syp][1]
                                        covered_ms.update(_year_months(syp))
                                for syp in sub_yps:
                                    if syp in explicit_sub_yps:
                                        continue
                                    for mp_s in _year_months(syp):
                                        if mp_s in parsed_other:
                                            covered_sum += parsed_other[mp_s][1]
                                            covered_ms.add(mp_s)
                                uncovered_ms = [
                                    mp_a for mp_a in all_ms if mp_a not in covered_ms
                                ]
                                if uncovered_ms:
                                    per_month = (float(v_orig) - covered_sum) / float(
                                        len(uncovered_ms)
                                    )
                                    for syp in sub_yps:
                                        if syp in explicit_sub_yps:
                                            continue
                                        syp_ms = _year_months(syp)
                                        syp_uncov = [
                                            m for m in syp_ms if m not in covered_ms
                                        ]
                                        if len(syp_uncov) == 12:
                                            out_d[str(syp)] = per_month * 12.0
                                        else:
                                            for m in syp_uncov:
                                                out_d[str(m)] = per_month
                            else:
                                for syp in sub_yps:
                                    if str(syp) not in out_d:
                                        out_d[str(syp)] = v_orig
                            modified = True
                    parsed_entries = {}
                    for k, v in list(out_d.items()):
                        if v is None:
                            continue
                        try:
                            parsed_entries[pe_periods.period(str(k))] = (k, v)
                        except Exception:
                            pass
                    for yp in mixed_ltci_years:
                        if yp not in parsed_entries:
                            continue
                        y_key, y_val = parsed_entries[yp]
                        explicit_months = {
                            p_k: v_k
                            for p_k, (_, v_k) in parsed_entries.items()
                            if p_k.unit == "month"
                            and p_k.size == 1
                            and yp.start <= p_k.start
                            and p_k.stop <= yp.stop
                        }
                        if ltci_set_input_name == "set_input_divide_by_period":
                            if (p_idx, yp) not in annual_axis_targets:
                                m_axes_for_py = monthly_axes_by_person_year.get(
                                    (p_idx, yp), []
                                )
                                dim_ids = {d_i for d_i, _, _ in m_axes_for_py}
                                if m_axes_for_py and len(dim_ids) == 1:
                                    dim_id = next(iter(dim_ids))
                                    par_m_bounds = {}
                                    ref_ax = m_axes_for_py[0][2]
                                    for _, mp_a, ax_a in m_axes_for_py:
                                        par_m_bounds[mp_a] = (
                                            float(ax_a["min"]),
                                            float(ax_a["max"]),
                                        )
                                    covered_s = set(explicit_months.keys()) | set(
                                        par_m_bounds.keys()
                                    )
                                    rem_months = [
                                        mp_y
                                        for mp_y in _year_months(yp)
                                        if mp_y not in covered_s
                                    ]
                                    if rem_months:
                                        exp_s = sum(
                                            float(mv)
                                            for mk, mv in explicit_months.items()
                                            if mk not in par_m_bounds
                                        )
                                        p_min_s = sum(
                                            b[0] for b in par_m_bounds.values()
                                        )
                                        p_max_s = sum(
                                            b[1] for b in par_m_bounds.values()
                                        )
                                        n_rem_s = float(len(rem_months))
                                        rem_min = (
                                            float(y_val) - exp_s - p_min_s
                                        ) / n_rem_s
                                        rem_max = (
                                            float(y_val) - exp_s - p_max_s
                                        ) / n_rem_s
                                        for rm in rem_months:
                                            ex_ax = dict(ref_ax)
                                            ex_ax["period"] = str(rm)
                                            ex_ax["min"] = rem_min
                                            ex_ax["max"] = rem_max
                                            static_extra_axes.setdefault(
                                                dim_id, []
                                            ).append(ex_ax)
                                elif m_axes_for_py and len(dim_ids) > 1:
                                    # Independent monthly axes across multiple
                                    # dimensions: reconcile remaining months in
                                    # post-expand_axes hook across full grid.
                                    covered_s = set(explicit_months.keys()) | {
                                        mp_a for _, mp_a, _ in m_axes_for_py
                                    }
                                    rem_months = [
                                        mp_y
                                        for mp_y in _year_months(yp)
                                        if mp_y not in covered_s
                                    ]
                                    if rem_months:
                                        pending_multidim.append(
                                            (
                                                p_idx,
                                                yp,
                                                ("static", float(y_val)),
                                                sorted(
                                                    covered_s, key=lambda x: x.start
                                                ),
                                                rem_months,
                                            )
                                        )
                                else:
                                    rem_months = [
                                        mp_y
                                        for mp_y in _year_months(yp)
                                        if mp_y not in explicit_months
                                    ]
                                    if rem_months:
                                        rem_val = (
                                            float(y_val)
                                            - sum(
                                                float(mv)
                                                for mv in explicit_months.values()
                                            )
                                        ) / float(len(rem_months))
                                        for rm in rem_months:
                                            out_d[str(rm)] = rem_val
                            out_d.pop(y_key, None)
                            modified = True
                        elif ltci_set_input is None:
                            if (p_idx, yp) not in annual_axis_targets:
                                for mp in ltci_month_periods:
                                    if (
                                        yp.start <= mp.start
                                        and mp.stop <= yp.stop
                                        and mp not in explicit_months
                                    ):
                                        out_d[str(mp)] = y_val
                                        modified = True
                    if modified:
                        p_data[ltci_key] = out_d
                if axes_list is not None:
                    new_axes = []
                    old_dim_to_new_dim = {}
                    axes_changed = False
                    for dim_i, dim in enumerate(axes_list):
                        if not isinstance(dim, list):
                            old_dim_to_new_dim[dim_i] = len(new_axes)
                            new_axes.append(dim)
                            continue
                        dim_monthly_axes = {}
                        for m_ax in dim:
                            if not (
                                isinstance(m_ax, dict) and m_ax.get("name") == ltci_key
                            ):
                                continue
                            m_p_raw = m_ax.get("period") or default_period
                            try:
                                m_p_obj = pe_periods.period(str(m_p_raw))
                            except Exception:
                                continue
                            if m_p_obj.unit == "month" and m_p_obj.size == 1:
                                m_idx = int(m_ax.get("index", 0))
                                dim_monthly_axes.setdefault(m_idx, {})[m_p_obj] = (
                                    float(m_ax["min"]),
                                    float(m_ax["max"]),
                                )
                        new_dim = []
                        dropped_covered_axes = []
                        for ax in dim:
                            if not (
                                isinstance(ax, dict) and ax.get("name") == ltci_key
                            ):
                                new_dim.append(ax)
                                continue
                            ax_p_raw = ax.get("period") or default_period
                            try:
                                ax_p_obj = pe_periods.period(str(ax_p_raw))
                            except Exception:
                                new_dim.append(ax)
                                continue
                            if ax_p_obj not in mixed_ltci_years:
                                new_dim.append(ax)
                                continue
                            ax_idx = int(ax.get("index", 0))
                            explicit_months = {}
                            if 0 <= ax_idx < len(person_keys_ltci):
                                p_d = people.get(person_keys_ltci[ax_idx])
                                if isinstance(p_d, dict) and ltci_key in p_d:
                                    raw_p_ltci = p_d.get(ltci_key)
                                    if isinstance(raw_p_ltci, dict):
                                        for mk, mv in raw_p_ltci.items():
                                            if mv is None:
                                                continue
                                            try:
                                                mp_o = pe_periods.period(str(mk))
                                                if (
                                                    mp_o.unit == "month"
                                                    and mp_o.size == 1
                                                    and ax_p_obj.start <= mp_o.start
                                                    and mp_o.stop <= ax_p_obj.stop
                                                ):
                                                    explicit_months[mp_o] = float(mv)
                                            except Exception:
                                                pass
                                    elif (
                                        raw_p_ltci is not None
                                        and default_period is not None
                                    ):
                                        try:
                                            dp_o = pe_periods.period(
                                                str(default_period)
                                            )
                                            if (
                                                dp_o.unit == "month"
                                                and dp_o.size == 1
                                                and ax_p_obj.start <= dp_o.start
                                                and dp_o.stop <= ax_p_obj.stop
                                            ):
                                                explicit_months[dp_o] = float(
                                                    raw_p_ltci
                                                )
                                        except Exception:
                                            pass
                            par_months = {
                                mp_k: bounds
                                for mp_k, bounds in dim_monthly_axes.get(
                                    ax_idx, {}
                                ).items()
                                if ax_p_obj.start <= mp_k.start
                                and mp_k.stop <= ax_p_obj.stop
                            }
                            all_m_axes_for_ax = monthly_axes_by_person_year.get(
                                (ax_idx, ax_p_obj), []
                            )
                            other_dim_m_axes = [
                                (dj, mpj, axj)
                                for dj, mpj, axj in all_m_axes_for_ax
                                if dj != dim_i
                            ]
                            if ltci_set_input_name == "set_input_divide_by_period":
                                covered = (
                                    set(explicit_months.keys())
                                    | set(par_months.keys())
                                    | {mpj for _, mpj, _ in other_dim_m_axes}
                                )
                                rem_months = [
                                    mp_y
                                    for mp_y in _year_months(ax_p_obj)
                                    if mp_y not in covered
                                ]
                                if rem_months and other_dim_m_axes:
                                    # Independent annual + monthly axes across
                                    # different dimensions: place a monthly
                                    # placeholder in this dimension and solve
                                    # exact (annual - covered) / n_rem post-grid.
                                    ph_ax = dict(ax)
                                    ph_ax["period"] = str(rem_months[0])
                                    new_dim.append(ph_ax)
                                    pending_multidim.append(
                                        (
                                            ax_idx,
                                            ax_p_obj,
                                            (
                                                "axis",
                                                dim_i,
                                                float(ax["min"]),
                                                float(ax["max"]),
                                                int(ax["count"]),
                                            ),
                                            sorted(covered, key=lambda x: x.start),
                                            rem_months,
                                        )
                                    )
                                    axes_changed = True
                                elif rem_months:
                                    exp_sum = sum(
                                        v
                                        for k, v in explicit_months.items()
                                        if k not in par_months
                                    )
                                    par_min_sum = sum(b[0] for b in par_months.values())
                                    par_max_sum = sum(b[1] for b in par_months.values())
                                    n_rem = float(len(rem_months))
                                    ax_min = (
                                        float(ax["min"]) - exp_sum - par_min_sum
                                    ) / n_rem
                                    ax_max = (
                                        float(ax["max"]) - exp_sum - par_max_sum
                                    ) / n_rem
                                    for rm in rem_months:
                                        m_ax = dict(ax)
                                        m_ax["period"] = str(rm)
                                        m_ax["min"] = ax_min
                                        m_ax["max"] = ax_max
                                        new_dim.append(m_ax)
                                    axes_changed = True
                                else:
                                    # All 12 months are already covered: always
                                    # drop the redundant annual axis so Core
                                    # never raises ValueError.
                                    dropped_covered_axes.append(
                                        (ax, ax_p_obj, explicit_months)
                                    )
                                    axes_changed = True
                            else:
                                cand_mps = sorted(
                                    (
                                        mp
                                        for mp in ltci_month_periods
                                        if ax_p_obj.start <= mp.start
                                        and mp.stop <= ax_p_obj.stop
                                        and mp not in explicit_months
                                        and mp not in par_months
                                    ),
                                    key=lambda p_k: p_k.start,
                                )
                                if cand_mps:
                                    for mp in cand_mps:
                                        m_ax = dict(ax)
                                        m_ax["period"] = str(mp)
                                        new_dim.append(m_ax)
                                    axes_changed = True
                                else:
                                    new_dim.append(ax)
                        if static_extra_axes.get(dim_i):
                            new_dim.extend(static_extra_axes[dim_i])
                            axes_changed = True
                        if not new_dim and dropped_covered_axes:
                            # Preserve grid dimension without empty-dim IndexError
                            # or colliding with genuine monthly sweeps in other
                            # dimensions by emitting a temporary sentinel-month
                            # axis that wrapped_expand_axes immediately removes.
                            ref_ax, ref_yp, _ref_exp = dropped_covered_axes[0]
                            dim_cnt = int(ref_ax.get("count", 1))
                            if dim_cnt > 1:
                                used_ps = {
                                    str(p_m) for p_m in ltci_month_periods
                                } | ltci_sentinel_periods
                                sentinel_str = None
                                for s_yr in range(1800, 1850):
                                    for s_mo in range(1, 13):
                                        cand = f"{s_yr:04d}-{s_mo:02d}"
                                        if cand not in used_ps:
                                            sentinel_str = cand
                                            break
                                    if sentinel_str is not None:
                                        break
                                ltci_sentinel_periods.add(sentinel_str)
                                const_ax = dict(ref_ax)
                                const_ax["period"] = sentinel_str
                                const_ax["min"] = 0.0
                                const_ax["max"] = 0.0
                                new_dim.append(const_ax)
                                pending_multidim.append(
                                    ("cleanup_sentinel", sentinel_str)
                                )
                            else:
                                # Single-point redundant dimension: omit cleanly.
                                continue
                        old_dim_to_new_dim[dim_i] = len(new_axes)
                        new_axes.append(new_dim)
                    if pending_multidim:
                        remapped_pending = []
                        for entry in pending_multidim:
                            if entry[0] != "cleanup_sentinel" and entry[2][0] == "axis":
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
            else:
                ltci_sentinel_periods = set()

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
                                supplied.add(str(pe_periods.period(str(raw_p))))
                            except Exception:
                                supplied.add(str(raw_p))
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
                    year_strs_to_drop = set()
                    if var_key == ltci_key:
                        parsed_all = {}
                        for cp in all_periods:
                            try:
                                parsed_all[cp] = pe_periods.period(cp)
                            except Exception:
                                pass
                        yr_cps = {
                            cp: p_o
                            for cp, p_o in parsed_all.items()
                            if p_o.unit == "year" and p_o.size == 1
                        }
                        mo_years = {
                            p_o.start.year
                            for p_o in parsed_all.values()
                            if p_o.unit == "month" and p_o.size == 1
                        }
                        for y_cp, y_po in yr_cps.items():
                            if y_po.start.year in mo_years:
                                year_strs_to_drop.add(y_cp)
                                for m_i in range(1, 13):
                                    expanded_periods.add(f"{y_po.start.year}-{m_i:02d}")
                        expanded_periods -= year_strs_to_drop
                    for pid, p_data in people.items():
                        if not isinstance(p_data, dict):
                            continue
                        supplied = person_periods.get(pid, set())
                        m_dict = {}
                        if isinstance(p_data.get(marker_key), dict):
                            m_dict.update(p_data[marker_key])
                        for cp in expanded_periods:
                            is_sup = cp in supplied
                            if not is_sup and year_strs_to_drop and len(cp) == 7:
                                is_sup = cp[:4] in supplied
                            m_dict[cp] = is_sup
                        p_data[marker_key] = m_dict
            if axes_changed and axes_list is not None:
                situation["axes"] = axes_list
        return situation

    def __init__(
        self,
        reform: tuple | None = None,
        start_instant: Annotated[
            str, "ISO date format YYYY-MM-DD"
        ] = DEFAULT_START_DATE,
        spm: dict | None = None,
    ):
        super().__init__(entities, reform=reform)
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
            if is_national_total_path(variable.uprating)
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
        if reform:
            # Applied after the parameter processing pipeline so that values
            # a reform inserts at future dates cannot act as defined values
            # during uprating/interpolation, which would freeze the years
            # between the last legislated value and the reform start at the
            # last legislated nominal value (issue #9075) — and before
            # structural-reform detection, which reads reformed parameter
            # values.
            self.apply_reform_set(reform)
            # Backdates parameters the reform added or replaced, as before.
            # Those it only updated already have a value dated by the start of
            # FIRST_MODELED_YEAR, and ``Parameter.update`` never removes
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

        if reform is not None:
            self.apply_reform_set(reform)

        self.add_variables(*create_50_state_variables())

        # Last, so reforms to a national total or to the population series
        # reach the per-capita series the variables uprate by.
        add_per_capita_uprating(self)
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
        system (see ``can_derive_reform_systems``).
        """
        if not self.can_derive_reform_systems():
            raise ValueError(
                "Only a system built without a reform, and unchanged since, "
                "can derive reform systems; build CountryTaxBenefitSystem("
                "reform=...) instead."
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
        build = self._unreformed_build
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
        result = super().modify_parameters(modifier_function)
        # Reforms applied after init (core's Simulation applies the reform
        # once more) must reach the derived per-capita series too.
        if getattr(self, "_per_capita_uprating_built", False):
            add_per_capita_uprating(self)
        return result

    def clone(self):
        return clone_spm_system(self)


system = CountryTaxBenefitSystem()


def _move_inputs_to_pre_response_variables(simulation):
    """Store aggregate inputs on the pre-response variables they derive from."""
    for aggregate, pre_response in PRE_RESPONSE_INPUTS.items():
        holder = simulation.get_holder(aggregate)
        for known_period in holder.get_known_periods():
            array = holder.get_array(known_period)
            simulation.set_input(pre_response, known_period, array)
            delete_input_values(holder, known_period)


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
        "state_code_str",
        "state_code",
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

    Core branches the baseline while it constructs a reformed simulation,
    before the wrappers move inputs and backfill ``state_code``. The branch
    therefore kept ``employment_income`` and ``weekly_hours_worked`` as
    inputs, left ``employment_income_before_lsr`` and
    ``weekly_hours_worked_before_lsr`` empty, and kept the stale
    ``input_variables``. Its TANF counted no earnings, and the baseline
    marginal tax rate that labor supply responses compare against erased
    pre-response wages. Branching again from the simulation, as core's
    ``subsample`` does, gives the baseline the same inputs as the reform.
    """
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
    # restore those bindings and remove inputs that exist only in the reform.
    rebuilt._rebind_holders()
    rebuilt._isolate_parameter_tracing()
    simulation.baseline = rebuilt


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
    wins, and datasets are unaffected because they carry ``state_fips`` rather
    than ``state_code_str``.
    """
    state_code = simulation.get_holder("state_code")
    if state_code.get_known_periods():
        # An explicit state_code (e.g. from a dataset or situation) wins.
        return
    state_code_str = simulation.get_holder("state_code_str")
    for known_period in state_code_str.get_known_periods():
        array = state_code_str.get_array(known_period)
        simulation.set_input("state_code", known_period, StateCode.encode(array))
        state_code_str.delete_arrays(known_period)


class Simulation(TobCalculationMixin, SPMSimulationMixin, CoreSimulation):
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
        start_instant: Annotated[str, "ISO date format YYYY-MM-DD"] = kwargs.pop(
            "start_instant", DEFAULT_START_DATE
        )
        args, kwargs = self._prepare_spm_system(
            args, kwargs, kwargs.pop("spm", None), start_instant
        )
        validate_section_911_batch_inputs(
            kwargs.get("situation"),
            kwargs.get("default_input_period") or self.default_input_period,
        )
        super().__init__(*args, **kwargs)

        reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters, start_instant
        )
        if reform is not None:
            self.apply_reform(reform)

        migrate_social_security_inputs(self)
        _move_inputs_to_pre_response_variables(self)
        # Geography backfill: state_code_str-only input -> state_code enum.
        _backfill_state_code_from_str(self)
        _sync_input_variables(self)
        _rebuild_baseline_branch(self)
        self._ltss_init_done = True

    def set_input(self, variable_name, period, value):
        super().set_input(variable_name, period, value)
        _after_ltss_set_input(self, super().set_input, variable_name, period)


_LTSS_EXPLICIT_MARKERS = {
    "medicaid_ltss_csra": "medicaid_ltss_csra_explicit_input_marker",
    "ar_medicaid_ltss_is_month_of_institutional_entry": "ar_medicaid_ltss_entry_month_explicit_marker",
    "ok_medicaid_ltss_is_month_of_separation_from_parents": "ok_medicaid_ltss_minor_separation_explicit_marker",
    "ky_medicaid_ltss_is_month_of_separation_from_parents": "ky_medicaid_ltss_minor_separation_explicit_marker",
    "ky_medicaid_ltss_is_month_of_institutional_separation": "ky_medicaid_ltss_institutional_separation_explicit_marker",
    "medicaid_ltss_long_term_care_insurance_income": "medicaid_ltss_ltci_explicit_input_marker",
    "medicaid_ltss_is_initial_eligibility_determination": "medicaid_ltss_initial_determination_explicit_marker",
}


def _after_ltss_set_input(simulation, super_set_input, variable_name, period):
    """Shared LTSS post-set_input marker sync and cache invalidation for Simulation & Microsimulation."""
    if not (
        getattr(simulation, "_ltss_init_done", False)
        or getattr(simulation, "parent_branch", None) is not None
    ):
        return
    from policyengine_core import periods as pe_periods

    p_obj = pe_periods.period(period)
    try:
        holder = simulation.get_holder(variable_name)
        if holder is not None:
            rec = getattr(holder, "_ltss_set_inputs", None)
            holder._ltss_set_inputs = (
                frozenset(rec) if rec is not None else frozenset()
            ) | {(simulation.branch_name, p_obj)}
    except Exception:
        pass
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
    tbs_vars = simulation.tax_benefit_system.variables
    all_ltss_deps = [
        v_name
        for v_name in tbs_vars
        if "medicaid_ltss" in v_name
        and v_name != variable_name
        and not v_name.endswith("_explicit_marker")
        and not v_name.endswith("_explicit_input_marker")
    ]
    should_invalidate = "medicaid_ltss" in variable_name
    if not should_invalidate:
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
                dh = simulation.get_holder(dep_v)
                if dh is not None and dh.get_known_periods(branch_name=branch):
                    should_invalidate = True
                    break
    if should_invalidate:
        touched_deps = set(all_ltss_deps)
        for pop in getattr(simulation, "populations", {}).values():
            for h_name in getattr(pop, "_holders", {}):
                if h_name != variable_name and not h_name.endswith("_explicit_marker"):
                    touched_deps.add(h_name)
        fc = getattr(simulation, "_fast_cache", None)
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


def _install_sparse_initial_flag_hook():
    orig_calc = CoreSimulation._calculate
    if getattr(orig_calc, "_resolves_ltss_sparse_initial_flags", False):
        return

    from functools import wraps

    @wraps(orig_calc)
    def _calculate_with_sparse_initial_flags(self, variable_name, period=None):
        result = orig_calc(self, variable_name, period)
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
        for kp in to_del:
            holder_obj.delete_arrays(kp, branch_name=branch)
            if _fast_cache is not None:
                _fast_cache.pop((var_key, kp), None)
        for inp_p, inp_arr in saved_inputs.items():
            if not _branch_owns_period(inp_p):
                holder_obj.set_input(inp_p, inp_arr, branch_name=branch)
        for inp_p, cache_arr in saved_raw_caches.items():
            if not _branch_owns_period(inp_p):
                holder_obj.put_in_cache(cache_arr, inp_p, branch)

    # Also clear carried-over non-input arrays for later months on variable_name
    # itself (e.g., setting July home_market_value after August was cached from June),
    # while preserving explicit future monthly inputs enclosed by cached annual sums.
    self_h = simulation.get_holder(variable_name)
    if self_h is not None:
        self_inputs = set(self_h.get_input_periods(branch_name=branch))
        is_sparse_flag = variable_name in _INITIAL_DEFAULT_FLAG_MARKERS
        if _fast_cache is not None:
            for k in [
                ck
                for ck in list(_fast_cache.keys())
                if ck[0] == variable_name
                and (is_sparse_flag or ck[1] not in self_inputs)
                and ck[1].start > p_obj.start
            ]:
                _fast_cache.pop(k, None)
        self_to_delete = [
            p_k
            for p_k in list(self_h.get_known_periods(branch_name=branch))
            if p_k not in self_inputs and p_k.start > p_obj.start
        ]
        _delete_periods_preserving_inputs(
            self_h, variable_name, self_to_delete, self_inputs
        )
    for dep in deps:
        if dep == variable_name or dep not in simulation.tax_benefit_system.variables:
            continue
        dep_h = simulation.get_holder(dep)
        if dep_h is None:
            continue
        input_periods = set(dep_h.get_input_periods(branch_name=branch))
        is_dep_sparse_flag = dep in _INITIAL_DEFAULT_FLAG_MARKERS
        if _fast_cache is not None:
            fc_keys = [
                k
                for k in list(_fast_cache.keys())
                if k[0] == dep
                and (is_dep_sparse_flag or k[1] not in input_periods)
                and (
                    (k[1].start <= p_obj.stop and p_obj.start <= k[1].stop)
                    or k[1].start >= p_obj.start
                )
            ]
            for k in fc_keys:
                _fast_cache.pop(k, None)
        to_delete = [
            kp
            for kp in list(dep_h.get_known_periods())
            if kp not in input_periods
            and (
                (kp.start <= p_obj.stop and p_obj.start <= kp.stop)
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


class Microsimulation(TobCalculationMixin, SPMSimulationMixin, CoreMicrosimulation):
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
        to the latest supported economic-assumption year. This option applies
        only to the default dataset, entity-level HDFStore paths, and
        USSingleYearDataset instances.
    """

    default_tax_benefit_system = CountryTaxBenefitSystem
    default_tax_benefit_system_instance = system
    default_dataset = DEFAULT_DATASET
    # Microdata stays in its base year: core labels a dataset without its own
    # year with the default input period, and values are not uprated for it.
    default_dataset_year = _DEFAULT_TIME_PERIOD
    default_role = "member"
    default_calculation_period = _DEFAULT_TIME_PERIOD
    default_input_period = _DEFAULT_TIME_PERIOD

    def __init__(self, *args, **kwargs):
        start_instant: Annotated[str, "ISO date format YYYY-MM-DD"] = kwargs.pop(
            "start_instant", DEFAULT_START_DATE
        )
        dataset_end_year: int | None = kwargs.pop("dataset_end_year", None)
        args, kwargs = self._prepare_spm_system(
            args, kwargs, kwargs.pop("spm", None), start_instant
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
        if dataset is not None and isinstance(dataset, str) and "cps_2023" in dataset:
            self.default_input_period = 2023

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
                from policyengine_us.data.economic_assumptions import (
                    extend_single_year_dataset,
                )

                single = USSingleYearDataset(file_path=local_path)
                multi = extend_single_year_dataset(single, end_year=dataset_end_year)
                kwargs["dataset"] = multi
            elif dataset_end_year is not None:
                raise ValueError(
                    "dataset_end_year applies only to entity-level "
                    "single-year datasets."
                )
        elif isinstance(dataset, USSingleYearDataset):
            from policyengine_us.data.economic_assumptions import (
                extend_single_year_dataset,
            )

            multi = extend_single_year_dataset(dataset, end_year=dataset_end_year)
            kwargs["dataset"] = multi
        elif dataset_end_year is not None:
            raise ValueError(
                "dataset_end_year applies only to entity-level single-year datasets."
            )
        # USMultiYearDataset instances are already extended and pass
        # through to core unchanged.

        super().__init__(*args, **kwargs)

        reform = create_structural_reforms_from_parameters(
            self.tax_benefit_system.parameters, start_instant
        )
        if reform is not None:
            self.apply_reform(reform)

        migrate_social_security_inputs(self)
        _move_inputs_to_pre_response_variables(self)
        # Geography backfill: state_code_str-only input -> state_code enum.
        # Datasets carry state_fips, so this only fires for situations that
        # explicitly supply state_code_str.
        _backfill_state_code_from_str(self)
        _sync_input_variables(self)
        _rebuild_baseline_branch(self)
        self._ltss_init_done = True

    def set_input(self, variable_name, period, value):
        super().set_input(variable_name, period, value)
        _after_ltss_set_input(self, super().set_input, variable_name, period)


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
