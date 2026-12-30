from policyengine_us.model_api import *


class vt_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Vermont earned income tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://tax.vermont.gov/sites/tax/files/documents/IN-112-2022.pdf#page=1"
    )
    defined_for = StateCode.VT

    def formula(tax_unit, period, parameters):
        federal_eitc = tax_unit("eitc", period)
        p = parameters(period).gov.states.vt.tax.income.credits.eitc
        if not p.enhanced_structure.in_effect:
            return federal_eitc * p.match

        qualifying_children = tax_unit("eitc_child_count", period)
        # An aggregate child count alone gives no ages or other facts
        # to distinguish qualifying relatives from qualifying children.
        aggregate_only = (tax_unit("tax_unit_count_dependents", period) == 0) & (
            qualifying_children == 0
        )
        count = where(
            aggregate_only,
            tax_unit("tax_unit_child_dependents", period),
            qualifying_children,
        )
        return federal_eitc * p.enhanced_structure.rate.calc(count)
