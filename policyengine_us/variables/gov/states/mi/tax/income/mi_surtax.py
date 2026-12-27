from policyengine_us.model_api import *


class mi_surtax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan surtax"
    defined_for = StateCode.MI
    unit = USD
    definition_period = YEAR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.contrib.states.mi.surtax
        if not p.in_effect:
            return 0
        taxable_income = tax_unit("mi_taxable_income", period)
        joint = tax_unit("tax_unit_is_joint", period)
        return where(
            joint,
            p.rate.joint.calc(taxable_income),
            p.rate.single.calc(taxable_income),
        )
