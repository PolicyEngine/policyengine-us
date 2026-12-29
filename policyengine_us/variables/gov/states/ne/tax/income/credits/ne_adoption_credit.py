from policyengine_us.model_api import *


class ne_adoption_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Nebraska adoption tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-3172",
        "https://nebraskalegislature.gov/FloorDocs/109/PDF/Slip/LB647.pdf#page=2",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_individual_income_tax_booklet.pdf#page=18",
    )
    defined_for = StateCode.NE

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ne.tax.income.credits.adoption
        federal_credit = tax_unit("federal_adoption_credit", period)
        return federal_credit * p.rate
