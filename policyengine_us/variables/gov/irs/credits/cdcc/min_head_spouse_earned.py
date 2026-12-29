from copy import copy
from functools import wraps

from policyengine_core.simulations import SimulationBuilder
from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_earned_income import (
    care_earnings,
)


def _remember_role_inputs(add_value):
    """On older Core, keep an unrelated role override off personal credit rows."""

    @wraps(add_value)
    def record(
        builder, entity, variable, instance_index, instance_id, period_str, value
    ):
        result = add_value(
            builder, entity, variable, instance_index, instance_id, period_str, value
        )
        if variable.name in ("head_earned", "spouse_earned") and value is not None:
            year = str(period_str)
            if year in builder.input_buffer.get("cdcc_earned_income", {}):
                values = builder.input_buffer[variable.name][year]
                if not hasattr(builder, "_cdcc_role_rows"):
                    builder._cdcc_role_rows = {}
                rows = builder._cdcc_role_rows.setdefault(variable.name, {})
                rows.setdefault(year, (values, set()))[1].add(instance_index)
        return result

    return record


def _preserve_sparse_earnings(finalize):
    """Keep the annual rows Core would otherwise fill with input zeros."""

    @wraps(finalize)
    def finalize_earnings(builder, population):
        if population.entity.key == TaxUnit.key and population.simulation is not None:
            population.simulation._cdcc_has_input_rows = hasattr(builder, "input_rows")
            entries = {}
            for name in (
                "head_earned",
                "spouse_earned",
                "min_head_spouse_earned",
                "cdcc_earned_income",
            ):
                for year, (values, rows) in (
                    getattr(
                        builder, "input_rows", getattr(builder, "_cdcc_role_rows", {})
                    )
                    .get(name, {})
                    .items()
                ):
                    if (
                        len(rows) == len(values)
                        or builder.input_buffer.get(name, {}).get(year) is not values
                    ):
                        continue
                    mask = np.zeros(len(values), dtype=bool)
                    mask[list(rows)] = True
                    entity = Person if name == "cdcc_earned_income" else TaxUnit
                    repeats = builder.get_count(entity.plural) // len(values)
                    entries[name, year] = (
                        np.tile(mask, repeats),
                        np.tile(values, repeats),
                    )
            if entries:
                population.simulation._cdcc_entries = entries
                # A combined input bypasses the formula altogether. Keep sparse
                # overrides for the formula, leaving complete arrays with Core.
                name = "min_head_spouse_earned"
                if name in builder.input_buffer:
                    builder = copy(builder)
                    builder.input_buffer = builder.input_buffer.copy()
                    builder.input_buffer[name] = {
                        year: values
                        for year, values in builder.input_buffer[name].items()
                        if (name, year) not in entries
                    }
        return finalize(builder, population)

    finalize_earnings._preserves_cdcc_entries = True
    return finalize_earnings


if not getattr(
    SimulationBuilder.finalize_variables_init, "_preserves_cdcc_entries", False
):
    if not hasattr(SimulationBuilder(), "input_rows"):
        SimulationBuilder.add_variable_value = _remember_role_inputs(
            SimulationBuilder.add_variable_value
        )
    SimulationBuilder.finalize_variables_init = _preserve_sparse_earnings(
        SimulationBuilder.finalize_variables_init
    )


def earnings_entry(population, name, period):
    """Return an annual mask and amounts, or None for a calculated variable."""
    simulation = population.simulation
    sparse = getattr(simulation, "_cdcc_entries", {}).get((name, str(period)))
    if has_input_for_period(simulation, name, period):
        values = population(name, period)
        if (
            sparse is None
            or name == "min_head_spouse_earned"
            or not np.array_equal(values, sparse[1])
        ):
            return np.ones_like(values, dtype=bool), values
        return sparse[0], values
    if name == "min_head_spouse_earned":
        return sparse
    return None


def exclusion_earnings(tax_unit, period, role):
    name = f"{role}_earned"
    amount = tax_unit(name, period)
    if not getattr(tax_unit.simulation, "_cdcc_has_input_rows", True):
        return amount
    entry = earnings_entry(tax_unit, name, period)
    if entry is not None and entry[0].all():
        return amount
    person = tax_unit.members
    personal = earnings_entry(person, "cdcc_earned_income", period)
    is_role = person(f"is_tax_unit_{role}", period)
    if personal is not None:
        entered, earnings = personal
        missing = is_role & ~entered
        # Lines 18 and 19 omit benefits. Before the self-employment rates
        # start, only supplied adjusted earnings can restore a missing row.
        if missing.any() and (
            period.start.year >= 2013
            or has_input_for_period(tax_unit.simulation, "adjusted_earnings", period)
        ):
            earnings = where(missing, care_earnings(person, period), earnings)
    elif entry is None:
        return amount
    else:
        earnings = person("cdcc_earned_income", period)
    calculated = tax_unit.sum(is_role * earnings)
    return calculated if entry is None else where(entry[0], amount, calculated)


def lesser_head_spouse_earned(
    tax_unit, period, parameters, head_earnings, spouse_earnings
):
    """
    IRC section 21(d)(1)-(2) earned income limit from the head's and
    spouse's earned income. States that measure earned income their own
    way, such as California, pass their own head and spouse amounts.
    """
    p = parameters(period).gov.irs.credits.cdcc
    is_joint = tax_unit("tax_unit_is_joint", period)
    person = tax_unit.members
    is_head = person("is_tax_unit_head", period)
    is_spouse = person("is_tax_unit_spouse", period)
    floor_eligible = person("cdcc_income_floor_eligible", period)

    head_floor_eligible = tax_unit.sum(is_head * floor_eligible) > 0
    spouse_floor_eligible = tax_unit.sum(is_spouse * floor_eligible) > 0

    # IRC section 21(d)(2): a spouse who is a student or incapable of
    # self-care is deemed to earn at least this floor, but only one spouse
    # may be deemed. Deem whichever eligible spouse yields the larger
    # lesser-of-earnings, leaving the other spouse's actual earnings.
    # When both spouses are floor-eligible and neither earns, the
    # non-deemed spouse's earnings stay zero, so the lesser of earnings
    # is zero (Treas. Reg. 1.21-2(b)(4)(iii); (c), Example 3).
    qualifying_individuals = tax_unit("count_cdcc_eligible", period)
    floor = p.deemed_earned_income.calc(qualifying_individuals)
    no_deem = min_(head_earnings, spouse_earnings)
    deem_head = where(
        head_floor_eligible,
        min_(max_(head_earnings, floor), spouse_earnings),
        0,
    )
    deem_spouse = where(
        spouse_floor_eligible,
        min_(max_(spouse_earnings, floor), head_earnings),
        0,
    )
    joint_earnings = max_(no_deem, max_(deem_head, deem_spouse))

    # Source conflict us:dependent-care-exclusion-separate-filer-income
    return where(is_joint, joint_earnings, head_earnings)


class min_head_spouse_earned(Variable):
    value_type = float
    entity = TaxUnit
    label = "Lesser of head and spouse's CDCC earned income"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s21/#d"

    def formula(tax_unit, period, parameters):
        limit = lesser_head_spouse_earned(
            tax_unit,
            period,
            parameters,
            exclusion_earnings(tax_unit, period, "head"),
            exclusion_earnings(tax_unit, period, "spouse"),
        )
        entry = earnings_entry(tax_unit, "min_head_spouse_earned", period)
        return limit if entry is None else where(entry[0], entry[1], limit)
