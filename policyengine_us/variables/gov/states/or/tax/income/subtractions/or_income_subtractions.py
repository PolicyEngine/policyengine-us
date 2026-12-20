from policyengine_us.model_api import *


class or_income_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR income subtractions"
    unit = USD
    documentation = (
        "Aggregates Oregon Form OR-40 / Schedule OR-ASC income subtractions "
        "excluding Oregon's federal Schedule 1-A conformity subtractions "
        "(or_schedule_1a_subtractions), which are subtracted separately in "
        "or_agi. To avoid double-counting when entering saved Form OR-40 line "
        "14 totals, enter only subtractions not already separately modeled "
        "(e.g. excluding federal tax liability subtraction) in "
        "or_other_subtractions, and record any Schedule 1-A portion included "
        "in or_other_subtractions via or_schedule_1a_subtraction_overlap."
    )
    definition_period = YEAR
    reference = (
        "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2021.pdf#page=13",
        "https://www.oregonlegislature.gov/bills_laws/ors/ors316.html",  # Subsection 316.800
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.subtractions
        total_subtractions = add(tax_unit, period, p.subtractions)
        # Prevent negative subtractions from acting as additions
        return max_(0, total_subtractions)
