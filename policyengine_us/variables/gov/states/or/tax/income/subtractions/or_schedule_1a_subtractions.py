from policyengine_us.model_api import *


class or_schedule_1a_subtractions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon Schedule 1-A subtractions"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2025.pdf#page=70"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.subtractions
        total = np.zeros(tax_unit.count, dtype=float)
        for name in p.schedule_1a:
            total = total + max_(0, tax_unit(name, period))
        return total
