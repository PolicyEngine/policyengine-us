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
_flat_reports = ContextVar("loading_ne_child_care_flat_reports", default=None)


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
    build_from_variables = SimulationBuilder.build_from_variables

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
                list(axes)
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

    @wraps(build_from_variables)
    def build_flat(builder, tax_benefit_system, input_dict, simulation=None):
        token = _flat_reports.set(set())
        try:
            return build_from_variables(
                builder, tax_benefit_system, input_dict, simulation
            )
        finally:
            _flat_reports.reset(token)

    set_input = Holder.set_input

    @wraps(set_input)
    def set_reported_input(holder, period, array, branch_name="default"):
        result = set_input(holder, period, array, branch_name)
        if holder.variable.is_neutralized:
            return result
        name = holder.variable.name
        flat_reports = _flat_reports.get()
        if flat_reports is not None and name in _REPORTS.values():
            flat_reports.add((name, to_period(period)))
        report = _REPORTS.get(name)
        if report and not _loading_people.get():
            simulation = holder.simulation
            period = to_period(period)
            # A mask supplied in the same flat load also applies when it comes first.
            if flat_reports is not None and (report, period) in flat_reports:
                return result
            if (
                report in simulation.tax_benefit_system.variables
                and has_input_for_period(simulation, report, period)
            ):
                # A later dense input replaces the earlier sparse report.
                set_input(
                    simulation.get_holder(report),
                    period,
                    np.ones(holder.population.count, dtype=bool),
                    branch_name,
                )
        return result

    build._ne_child_care_input_tracking = True
    SimulationBuilder.build_from_entities = build
    SimulationBuilder.build_from_variables = build_flat
    Holder.set_input = set_reported_input
