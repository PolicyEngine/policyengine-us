from policyengine_us.model_api import *


class mo_wftc_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Missouri Working Families Tax Credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=143.177&bid=49978&hl="
    )
    defined_for = StateCode.MO

    # RSMo 143.177.3(1): "Beginning with the 2023 calendar year".
    def formula_2023(tax_unit, period, parameters):
        eligible = tax_unit("mo_wftc_eligible", period)
        federal_eitc = tax_unit("eitc", period)
        rate = parameters(period).gov.states.mo.tax.income.credits.wftc.match
        return eligible * federal_eitc * rate
