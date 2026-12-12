from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rental import (
    active_rental_income,
)
from policyengine_us.variables.gov.states.ga.dfcs.tanf.income._rounding import (
    drop_fractional_cents,
    sum_converted_income,
)


class ga_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Georgia TANF gross countable unearned income"
    unit = USD
    definition_period = MONTH
    # PDF pages 263-265, 273, 278
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=263"
    defined_for = StateCode.GA

    def formula(person, period, parameters):
        return person("tanf_gross_unearned_income", period)

    def formula_2023_05_01(person, period, parameters):
        sources = parameters(period).gov.hhs.tanf.cash.income.sources.unearned
        aggregate = person("tanf_gross_unearned_income", period)
        if has_input_for_period(
            person.simulation, "tanf_gross_unearned_income", period
        ):
            return drop_fractional_cents(aggregate)
        return sum_converted_income(person, period, sources)

    def formula_2025_02_01(person, period, parameters):
        sources = parameters(period).gov.states.ga.dfcs.tanf.income.sources.unearned
        aggregate = person("tanf_gross_unearned_income", period)
        active_rental = active_rental_income(person, period, parameters)
        if has_input_for_period(
            person.simulation, "tanf_gross_unearned_income", period
        ):
            # Any amount without a separately reported exclusion is countable.
            excluded = person("interest_income", period) + active_rental
            return drop_fractional_cents(
                aggregate - min_(max_(aggregate, 0), max_(excluded, 0))
            )
        passive_rental = person("rental_income", period) - active_rental
        return sum_converted_income(person, period, sources) + drop_fractional_cents(
            passive_rental
        )
