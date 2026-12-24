from policyengine_us.model_api import *


class in_agi_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Indiana adjusted gross income tax"
    definition_period = YEAR
    unit = USD
    reference = (
        # IC 6-3-2-1(b)(1)-(8)
        "https://iga.in.gov/laws/2026/ic/titles/6#6-3-2-1",
        # 2026 Form IT-40, line 8
        "https://forms.in.gov/Download.aspx?id=17294#page=1",
    )
    defined_for = StateCode.IN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["in"].tax.income
        in_agi = tax_unit("in_agi", period)
        return max_(0, in_agi * p.agi_rate)
