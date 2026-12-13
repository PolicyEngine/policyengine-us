import numpy as np
from policyengine_core.variables import QuantityType
from policyengine_us.model_api import (
    MONTH,
    MONTHS_IN_YEAR,
    YEAR,
    StateCode,
    add,
    has_input_for_period,
)


CENTS_PER_DOLLAR = 100


def monthly_countable_income(spm_unit, period, parameters):
    sources = parameters(
        period
    ).gov.states.ga.decal.caps.income.countable_income.sources
    person = spm_unit.members
    is_adult = person("is_adult", period.this_year)
    return spm_unit.sum(add(person, period, sources) * is_adult)


def annual_countable_income_cents(spm_unit, period, parameters):
    gov = parameters(period).gov
    simulation = spm_unit.simulation
    variable = "ga_caps_countable_income"
    assessment = spm_unit.entity.get_variable(variable)

    # The shared function identifies the standard formula across system loads.
    if (
        assessment.get_formula(period) is not monthly_countable_income
        or assessment.definition_period != MONTH
        or assessment.defined_for != StateCode.GA.value
        or assessment.is_neutralized
        or getattr(gov.abolitions, variable, False)
        or has_input_for_period(simulation, variable, period)
    ):
        monthly_income = spm_unit(variable, period).astype(np.float64)
        return np.rint(monthly_income * (MONTHS_IN_YEAR * CENTS_PER_DOLLAR))

    person = spm_unit.members
    is_adult = person("is_adult", period.this_year)
    person_cents = 0
    for source in gov.states.ga.decal.caps.income.countable_income.sources:
        source_variable = person.entity.get_variable(source)
        if (
            source_variable.definition_period == YEAR
            and source_variable.quantity_type != QuantityType.STOCK
            and not getattr(gov.abolitions, source, False)
            and not has_input_for_period(simulation, source, period)
        ):
            annual_income = person(source, period.this_year).astype(np.float64)
        else:
            # Monthly sources and period-specific overrides follow the assessment month.
            monthly_income = person(source, period).astype(np.float64)
            annual_income = monthly_income * MONTHS_IN_YEAR
        person_cents = person_cents + np.rint(annual_income * CENTS_PER_DOLLAR)
    return spm_unit.sum(person_cents * is_adult)
