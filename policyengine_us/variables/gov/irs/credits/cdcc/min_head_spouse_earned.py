from copy import copy
from functools import wraps

from policyengine_core.periods import period as to_period
from policyengine_core.simulations import SimulationBuilder
from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.irs.credits.cdcc.cdcc_earned_income import (
    care_earnings,
)


def _stored_period(key):
    """Core stores a month's entry of an annual variable for the year it starts."""
    when = to_period(key)
    return str(when if when.unit == YEAR else when.start.period(YEAR))


def _preserve_sparse_earnings(finalize):
    """Keep the annual rows Core would otherwise fill with input zeros."""

    @wraps(finalize)
    def finalize_earnings(builder, population):
        if population.entity.key == TaxUnit.key and population.simulation is not None:
            entries = {}
            for name in (
                "head_earned",
                "spouse_earned",
                "min_head_spouse_earned",
                "cdcc_earned_income",
                "adjusted_earnings",
            ):
                noted = getattr(builder, "input_rows", {}).get(name, {})
                personal = name in ("cdcc_earned_income", "adjusted_earnings")
                plural = (Person if personal else TaxUnit).plural
                # A row's own annual entry replaces its entry for a month.
                for key in sorted(noted, key=lambda key: to_period(key).unit == YEAR):
                    values, rows = noted[key]
                    if builder.input_buffer.get(name, {}).get(key) is not values:
                        continue
                    count = builder.get_count(plural)
                    mask, amounts = entries.setdefault(
                        (name, _stored_period(key)),
                        (np.zeros(count, dtype=bool), np.zeros(count, np.float32)),
                    )
                    # Axes repeat the situation's rows in every cell.
                    cell_rows = np.arange(count) % builder.entity_counts[plural]
                    given = np.isin(cell_rows, list(rows))
                    mask[given] = True
                    amounts[given] = np.tile(values, count // len(values))[given]
            # Core keeps the entries that cover everybody.
            entries = {
                slot: entry for slot, entry in entries.items() if not entry[0].all()
            }
            if entries:
                population.simulation._cdcc_entries = entries
                # A combined input bypasses the formula altogether. Keep sparse
                # overrides for the formula, leaving complete arrays with Core.
                name = "min_head_spouse_earned"
                if name in builder.input_buffer:
                    builder = copy(builder)
                    builder.input_buffer = builder.input_buffer.copy()
                    builder.input_buffer[name] = {
                        key: values
                        for key, values in builder.input_buffer[name].items()
                        if (name, _stored_period(key)) not in entries
                    }
        return finalize(builder, population)

    finalize_earnings._preserves_cdcc_entries = True
    return finalize_earnings


if not getattr(
    SimulationBuilder.finalize_variables_init, "_preserves_cdcc_entries", False
):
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
        # start, only a person's own adjusted earnings can restore their row.
        if period.start.year < 2013:
            adjusted = earnings_entry(person, "adjusted_earnings", period)
            missing = missing & (adjusted is not None and adjusted[0])
        if missing.any():
            earnings = where(missing, care_earnings(person, period), earnings)
    elif entry is None:
        return amount
    else:
        earnings = person("cdcc_earned_income", period)
    calculated = tax_unit.sum(is_role * earnings)
    return calculated if entry is None else where(entry[0], amount, calculated)


def lesser_head_spouse_earned(
    tax_unit, period, parameters, head_earnings, spouse_earnings, federal_credit=False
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
    if federal_credit:
        # Section 21(d)(2) uses the applicable section 21(c) dollar limit.
        qualifying_individuals = qualifying_individuals + tax_unit.sum(
            person("cdcc_child_turning_13", period)
        )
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
