"""Keep track of which units supplied a childcare input in a household batch."""

from functools import wraps

import numpy as np
from policyengine_core.periods import key_period_size
from policyengine_core.periods import period as to_period
from policyengine_core.simulations.simulation_builder import SimulationBuilder

from policyengine_us.tools.general import has_input_for_period

CHILDCARE_TOTALS = (
    "tax_unit_childcare_expenses",
    "childcare_expenses",
    "child_care_subsidies",
    "co_child_care_subsidies",
)
TRACKED_INPUTS = (
    *CHILDCARE_TOTALS,
    "pre_subsidy_childcare_expenses",
    "co_ccap_is_in_entry_process",
    "co_ccap_is_in_re_determination_process",
    "monthly_age",
    "is_cdcc_eligible",
)


def childcare_input_mask(population, name, period):
    simulation = population.simulation
    if not has_input_for_period(simulation, name, period):
        return False
    holder = simulation.get_holder(name)
    # Inputs from datasets or set_input supply a value for every entity.
    # The store number also distinguishes a replacement of a sparse input.
    masks = getattr(simulation, "_childcare_input_masks", {})
    for branch in simulation._get_visible_branch_names():
        number = holder._stored_sequence_number(period, branch)
        if number is not None:
            return masks.get((name, period, number), True)
    return True


def install_childcare_input_tracking():
    build = SimulationBuilder.build_from_entities

    @wraps(build)
    def build_from_entities(builder, tax_benefit_system, input_dict, simulation=None):
        simulation = build(builder, tax_benefit_system, input_dict, simulation)
        if not getattr(tax_benefit_system, "_track_childcare_inputs", False):
            return simulation

        masks = {}
        axes = input_dict.get("axes") or ()
        for name in TRACKED_INPUTS:
            if name not in builder.input_buffer:
                continue
            holder = simulation.get_holder(name)
            entity = holder.variable.entity.plural
            ids = builder.entity_ids[entity]
            rows = input_dict.get(entity, {})
            by_period = {}
            for index, entity_id in enumerate(ids):
                values = rows.get(entity_id, {}).get(name)
                if not isinstance(values, dict):
                    values = {builder.default_period: values}
                for date, value in values.items():
                    if value is not None:
                        mask = by_period.setdefault(
                            to_period(date), np.zeros(len(ids), dtype=bool)
                        )
                        mask[index] = True
            for dimension in axes:
                for axis in dimension:
                    if axis["name"] == name:
                        date = to_period(axis.get("period", builder.default_period))
                        mask = by_period.setdefault(
                            date, np.zeros(len(ids), dtype=bool)
                        )
                        mask[axis.get("index", 0)] = True

            # Core can store a whole year's input starting in the supplied
            # month. Match the stored starts instead of subdividing a month.
            stored_periods = holder.get_input_periods()
            for source_period in sorted(by_period, key=key_period_size):
                for period in stored_periods:
                    if not source_period.start <= period.start <= source_period.stop:
                        continue
                    number = holder._stored_sequence_number(period)
                    if number is not None:
                        mask = np.tile(
                            by_period[source_period],
                            holder.population.count // len(ids),
                        )
                        masks.setdefault((name, period, number), mask)
        simulation._childcare_input_masks = masks
        return simulation

    SimulationBuilder.build_from_entities = build_from_entities
