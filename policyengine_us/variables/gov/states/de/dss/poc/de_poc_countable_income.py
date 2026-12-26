from policyengine_us.model_api import *
from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
    PRE_RESPONSE_INPUTS,
)


class de_poc_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware Purchase of Care countable income"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.DE
    reference = "https://regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/11003.shtml"

    adds = "gov.states.de.dss.poc.income.countable_income.sources"


def entered_values(population, name, period):
    """Recover row-level inputs before Core fills missing cells with defaults."""
    simulation = population.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get(population.entity.plural)
    if not rows or population.count % len(rows):
        return None
    default = getattr(simulation, "_ltss_builder_default_period", None) or getattr(
        simulation, "default_input_period", None
    )

    def read(value):
        # A yearly entry of a monthly variable counts for each month of that year.
        year = period.start.year
        if isinstance(value, dict):
            keys = (str(period), str(year), year)
            return next(
                (value[key] for key in keys if value.get(key) is not None), None
            )
        if default:
            when = to_period(default)
            if YEAR in (when.unit, period.unit):
                return value if when.start.year == year else None
            return value if when == period else None
        return value

    # The input builder stores wages under their pre-response names.
    base = PRE_RESPONSE_INPUTS.get(name)
    values = []
    for row in rows.values():
        value = read(row.get(name))
        if value is None and base:
            value = read(row.get(base))
        values.append(value)
    # Axes repeat the same base population for each point.
    return values * (population.count // len(rows))


def reported(population, name, period):
    base = PRE_RESPONSE_INPUTS.get(name)
    if not has_input_for_period(population.simulation, name, period) and not (
        base and has_input_for_period(population.simulation, base, period)
    ):
        return np.zeros(population.count, dtype=bool)
    values = entered_values(population, name, period)
    if values is None:
        # Flat inputs and direct array writes cover the whole population.
        return np.ones(population.count, dtype=bool)
    return np.array([value is not None for value in values])


def income_period(person, name, month):
    # SSI is monthly, while earnings and most other sources are annual.
    unit = person.simulation.get_holder(name).variable.definition_period
    return month if unit == MONTH else month.this_year
