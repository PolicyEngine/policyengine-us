from policyengine_core.simulations.simulation import _latest_input_key

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mt.tax.income.subtractions.military_retirement.mt_military_retirement_exemption import (
    tax_year_input,
)


def _saved_wmre(person, period):
    name = "mt_other_subtractions"
    other_subtractions = max_(0, person(name, period))
    simulation = person.simulation
    holder = simulation.get_holder(name)
    variable = holder.variable
    input_periods = holder.get_input_periods(simulation.branch_name)
    source_period = period
    if period not in input_periods and variable.get_formula(period) is None:
        # Match Core's source selection using only branch-visible inputs.
        # Core caches carried results as derived values.
        earlier_annual_inputs = [
            p for p in input_periods if p.unit == YEAR and p.start < period.start
        ]
        if variable.uprating is not None and earlier_annual_inputs:
            source_period = max(
                earlier_annual_inputs, key=lambda p: _latest_input_key(p, YEAR)
            )
        elif simulation.tax_benefit_system.auto_carry_over_input_variables:
            source_period = max(
                (p for p in input_periods if p.start <= period.start),
                key=lambda p: _latest_input_key(p, YEAR),
                default=period,
            )

    reported = max_(
        0,
        tax_year_input(
            person,
            "mt_military_retirement_exemption_in_other_subtractions",
            source_period.this_year,
        ),
    )
    if source_period == period:
        return min_(reported, other_subtractions)

    source_amount = max_(0, holder.get_array(source_period, simulation.branch_name))
    marked_share = min_(reported, source_amount) / where(
        source_amount > 0, source_amount, 1
    )
    return other_subtractions * marked_share


class mt_subtractions(Variable):
    value_type = float
    entity = Person
    label = "Montana income subtractions"
    documentation = (
        "Subtractions from federal adjusted gross income through 2023 and from "
        "federal taxable income from 2024."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://archive.legmt.gov/bills/2023/mca/title_0150/chapter_0300/part_0210/section_0100/0150-0300-0210-0100.html",
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2022_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=5",
        # MCA 15-30-2120(3) governs the subtractions from 2024.
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",
    )
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.subtractions
        total_subtractions = add(person, period, p.subtractions)
        if "mt_other_subtractions" in p.subtractions:
            total_subtractions = total_subtractions - _saved_wmre(person, period)
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
