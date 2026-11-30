from policyengine_core.data_storage.store_history import next_sequence_number

from policyengine_us.model_api import *


class or_tax_before_credits_in_prior_year(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR tax before credits in prior year"
    unit = USD
    documentation = (
        "Oregon income tax before credits for the prior tax year, the base of "
        "the kicker credit claimed on the current-year return. Uses the prior "
        "year's supplied Oregon income tax before credits when available. "
        "Otherwise, uses the current year's liability as a proxy."
    )
    definition_period = YEAR
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2025.pdf#page=18"
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        simulation = tax_unit.simulation
        variable = "or_income_tax_before_credits"
        prior_year = period.last_year
        # The proxy also depends on whether a prior-year input is available.
        simulation.get_holder(variable)._record_store(
            prior_year, next_sequence_number()
        )
        if has_input_for_period(simulation, variable, prior_year):
            return tax_unit(variable, prior_year)
        return tax_unit(variable, period)
