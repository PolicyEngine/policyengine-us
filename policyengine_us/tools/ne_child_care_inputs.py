from contextvars import ContextVar
from functools import wraps

import numpy as np
from policyengine_core.holders import Holder
from policyengine_core.periods import period as to_period
from policyengine_core.simulations import SimulationBuilder

from policyengine_us.tools.general import has_input_for_period

ATTENDANCE_INPUT = "childcare_attending_days_per_month"
CHARGE_INPUT = "pre_subsidy_childcare_expenses"
_REPORTS = {
    ATTENDANCE_INPUT: "ne_child_care_subsidy_attendance_reported",
    CHARGE_INPUT: "ne_child_care_subsidy_charge_reported",
}
_loading_people = ContextVar("loading_ne_child_care_inputs", default=False)


def reported_child_care_input(person, variable, year):
    """Identify reported rows in the exact year, including reported zeros."""
    simulation = person.simulation
    # Register the input dependency even when a caller overrides the rate cap.
    values = person(variable, year)
    if not has_input_for_period(simulation, variable, year):
        return np.zeros_like(values, dtype=bool)
    report = _REPORTS[variable]
    if has_input_for_period(simulation, report, year):
        return person(report, year)
    # A flat array supplies a value for every person.
    return np.ones_like(values, dtype=bool)


def install_ne_child_care_input_tracking():
    build_from_entities = SimulationBuilder.build_from_entities
    if getattr(build_from_entities, "_ne_child_care_input_tracking", False):
        return

    @wraps(build_from_entities)
    def build(builder, tax_benefit_system, input_dict, simulation=None):
        people_key = tax_benefit_system.person_entity.plural
        people = input_dict.get(people_key)
        reports = {
            variable: report
            for variable, report in _REPORTS.items()
            if report in tax_benefit_system.variables
        }
        if not reports or not isinstance(people, dict):
            return build_from_entities(
                builder, tax_benefit_system, input_dict, simulation
            )

        # Core fills omitted rows with zero. Preserve which rows were supplied
        # before it combines the person records into arrays.
        marked_people = {}
        for name, fields in people.items():
            marked_people[name] = fields
            if not isinstance(fields, dict):
                continue
            for variable, report in reports.items():
                if variable not in fields:
                    continue
                values = fields[variable]
                if not isinstance(values, dict):
                    values = {builder.default_period: values}
                supplied = {
                    year: True for year, value in values.items() if value is not None
                }
                if not supplied:
                    continue
                explicit = fields.get(report)
                if isinstance(explicit, dict):
                    supplied.update(explicit)
                elif explicit is not None:
                    supplied[builder.default_period] = explicit
                marked_people[name] = {**marked_people[name], report: supplied}

        marked_input = {**input_dict, people_key: marked_people}
        if input_dict.get("axes"):
            marked_input["axes"] = [
                axes
                + [
                    {**axis, "name": reports[axis["name"]], "min": 1, "max": 1}
                    for axis in axes
                    if axis["name"] in reports
                ]
                for axes in input_dict["axes"]
            ]

        token = _loading_people.set(True)
        try:
            return build_from_entities(
                builder, tax_benefit_system, marked_input, simulation
            )
        finally:
            _loading_people.reset(token)

    set_input = Holder.set_input

    @wraps(set_input)
    def set_reported_input(holder, period, array, branch_name="default"):
        result = set_input(holder, period, array, branch_name)
        report = _REPORTS.get(holder.variable.name)
        if report and not _loading_people.get() and not holder.variable.is_neutralized:
            simulation = holder.simulation
            period = to_period(period)
            if (
                report in simulation.tax_benefit_system.variables
                and has_input_for_period(simulation, report, period)
            ):
                # A later dense input replaces the earlier sparse report.
                simulation.get_holder(report).set_input(
                    period, np.ones(holder.population.count, dtype=bool), branch_name
                )
        return result

    build._ne_child_care_input_tracking = True
    SimulationBuilder.build_from_entities = build
    Holder.set_input = set_reported_input
