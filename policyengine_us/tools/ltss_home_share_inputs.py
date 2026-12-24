"""Synchronize home-ownership share explicit markers across standalone Core paths."""

from contextvars import ContextVar
from functools import wraps

import numpy as np

from policyengine_core import periods as pe_periods
from policyengine_core.holders import Holder
from policyengine_core.simulations.simulation_builder import SimulationBuilder
from policyengine_core.tools import simulation_dumper

_HOME_SHARE_MARKER_MAP = {
    "medicaid_ltss_home_ownership_share": "medicaid_ltss_home_ownership_share_explicit_marker",
    "medicaid_ltss_home_ownership_share_numerator": "medicaid_ltss_home_ownership_share_numerator_explicit_marker",
    "medicaid_ltss_home_ownership_share_denominator": "medicaid_ltss_home_ownership_share_denominator_explicit_marker",
}

_IN_BUILDER_LOAD = ContextVar("ltss_home_share_in_builder", default=False)
_IN_SYNC = ContextVar("ltss_home_share_in_sync", default=False)


def install_ltss_home_share_sync():
    """Keep home-ownership share explicit markers synced on post-build set_input."""
    if getattr(Holder.set_input, "_syncs_ltss_home_share_markers", False):
        return

    orig_holder_set_input = Holder.set_input

    @wraps(orig_holder_set_input)
    def synced_holder_set_input(holder, period, array, branch_name="default"):
        result = orig_holder_set_input(holder, period, array, branch_name)
        if _IN_SYNC.get() or _IN_BUILDER_LOAD.get():
            return result
        var_name = holder.variable.name
        marker_name = _HOME_SHARE_MARKER_MAP.get(var_name)
        if marker_name is None:
            return result
        sim = getattr(holder, "simulation", None)
        if sim is None:
            return result
        tbs = getattr(sim, "tax_benefit_system", None)
        if not getattr(tbs, "_ltss_home_share_sync", False):
            return result
        token = _IN_SYNC.set(True)
        try:
            marker_h = sim.get_holder(marker_name)
            if marker_h is not None:
                p_obj = pe_periods.period(period)
                n_people = sim.populations["person"].count
                orig_holder_set_input(
                    marker_h,
                    p_obj,
                    np.full(n_people, 2, dtype=np.int32),
                    branch_name,
                )
        finally:
            _IN_SYNC.reset(token)
        return result

    synced_holder_set_input._syncs_ltss_home_share_markers = True
    Holder.set_input = synced_holder_set_input

    orig_build_from_entities = SimulationBuilder.build_from_entities

    @wraps(orig_build_from_entities)
    def wrapped_build_from_entities(self, tax_benefit_system, input_dict, *args, **kw):
        token = _IN_BUILDER_LOAD.set(True)
        try:
            return orig_build_from_entities(
                self, tax_benefit_system, input_dict, *args, **kw
            )
        finally:
            _IN_BUILDER_LOAD.reset(token)

    SimulationBuilder.build_from_entities = wrapped_build_from_entities

    orig_restore_simulation = simulation_dumper.restore_simulation

    @wraps(orig_restore_simulation)
    def wrapped_restore_simulation(*args, **kwargs):
        token = _IN_BUILDER_LOAD.set(True)
        try:
            return orig_restore_simulation(*args, **kwargs)
        finally:
            _IN_BUILDER_LOAD.reset(token)

    simulation_dumper.restore_simulation = wrapped_restore_simulation
