from policyengine_us.model_api import *


class co_ptc_rebate_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Property Tax/Rent/Heat Rebate total income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://colorado.public.law/statutes/crs_39-31-101",
        # PDF pages 9-10, Lines 1-7
        "https://tax.colorado.gov/sites/default/files/documents/Book104PTC_2025.pdf#page=9",
    )
    defined_for = StateCode.CO

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.co.tax.property.ptc_rebate.income
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        sources = add(person, period, p.sources)
        subtractions = add(person, period, p.subtractions)
        return max_(tax_unit.sum(head_or_spouse * (sources - subtractions)), 0)
