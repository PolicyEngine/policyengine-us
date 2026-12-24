from policyengine_us.model_api import *


class in_additional_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana additional exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://iga.in.gov/laws/2024/ic/titles/6#6-3-1-3.5",  # (a)(5)(A)
        "https://www.in.gov/dor/files/ib117.pdf#page=3",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income.exemptions.additional
        child_count = tax_unit("in_qualifying_child_count", period)
        first_year_count = tax_unit("in_first_year_qualifying_child_count", period)
        other_count = child_count - first_year_count
        return other_count * p.amount + first_year_count * p.first_year.amount
