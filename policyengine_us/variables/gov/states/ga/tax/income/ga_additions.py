from policyengine_us.model_api import *


class ga_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia additions to federal adjusted gross income"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://dor.georgia.gov/document/document/2022-it-511-individual-income-tax-booklet/download#page=15",
        "https://www.zillionforms.com/2021/I2122607361.PDF#page14",
    )
    defined_for = StateCode.GA

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.additions
        return tax_unit_non_dep_add(tax_unit, period, p.additions)
