from policyengine_us.model_api import *


class pa_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Pennsylvania Working Pennsylvanians Tax Credit"
    defined_for = StateCode.PA
    unit = USD
    definition_period = YEAR
    reference = (
        # Article XVI-W.2: the credit, and its first taxable years.
        "https://www.palegis.us/legislation/bills/text/PDF/2025/0/HB0416/PN2576#page=50",
        "https://www.palegis.us/legislation/bills/text/PDF/2025/0/HB0416/PN2576#page=52",
    )

    # Section 1606-W.2: "taxable years beginning after December 31, 2024".
    def formula_2025(tax_unit, period, parameters):
        federal_eitc = tax_unit("eitc", period)
        p = parameters(period).gov.states.pa.tax.income.credits.eitc
        return federal_eitc * p.match
