"""Preserve person-level presence of legacy SSI inputs for South Carolina OSS."""

import numpy as np
from policyengine_core.periods import period as to_period

from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)


SSI_INCOME_PRESENCE = {
    "ssi_countable_income": "sc_ssi_annual_income_supplied",
    "ssi_countable_income_monthly": "sc_ssi_monthly_income_supplied",
}


def mark_oss_income_inputs(situation, default_period):
    people = situation.get("people")
    if not isinstance(people, dict):
        return situation

    # Core fills missing slots in an entity input array with zero. Retain
    # which zeros the household actually supplied before Core builds arrays.
    for details in people.values():
        if not isinstance(details, dict):
            continue
        for income, presence in SSI_INCOME_PRESENCE.items():
            values = details.get(income)
            if values is None:
                continue
            if not isinstance(values, dict):
                if default_period is None:
                    continue
                values = {default_period: values}
            details[presence] = {
                period: True for period, value in values.items() if value is not None
            }

    for axes in situation.get("axes") or ():
        for axis in tuple(axes):
            if not isinstance(axis, dict):
                continue
            presence = SSI_INCOME_PRESENCE.get(axis.get("name"))
            if presence is not None:
                axes.append(dict(axis, name=presence, min=1, max=1))

    return situation


def oss_income_input(person, name, period, parameters):
    """Return a legacy input and its person mask, or None if none was supplied."""
    simulation = person.simulation
    holder = simulation.get_holder(name)
    # The SSI adapters record input dependencies and return zero for a
    # neutralized income. Only actual entries need a person-level mask.
    if name == "ssi_countable_income":
        value = annual_input(person, period, name)
    else:
        value = monthly_input(person, period, name)
    if value is None:
        return None
    if parameters(period).gov.abolitions[name] or not has_input_for_period(
        simulation, name, period
    ):
        return 0, True

    presence = SSI_INCOME_PRESENCE[name]
    mask_holder = simulation.get_holder(presence)
    branch = simulation.branch_name
    if has_input_for_period(simulation, presence, period) and (
        mask_holder._branch_storing(period, branch)
        == holder._branch_storing(period, branch)
    ):
        return value, person(presence, period)
    return value, True


def mark_full_oss_income_input(simulation, name, period):
    """A programmatic array supplies a value for every person."""
    presence = SSI_INCOME_PRESENCE.get(name)
    if presence is None:
        return
    period = to_period(period)
    if has_input_for_period(simulation, presence, period):
        simulation.get_holder(presence).set_input(
            period,
            np.ones(simulation.persons.count, dtype=bool),
            simulation.branch_name,
        )
