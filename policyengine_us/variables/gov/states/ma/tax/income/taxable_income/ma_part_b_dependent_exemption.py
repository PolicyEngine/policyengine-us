from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ma.tax.income._return_dependents import (
    return_dependents,
)


class ma_part_b_dependent_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "MA Part B dependent exemption"
    unit = USD
    definition_period = YEAR
    documentation = "Calculate the Part B exemption for the tax unit's dependents."
    reference = (
        "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleIX/Chapter62/Section3",
        "https://www.mass.gov/info-details/personal-income-tax-exemptions",
    )
    defined_for = StateCode.MA

    def formula(tax_unit, period, parameters):
        tax = parameters(period).gov.states.ma.tax.income
        person = tax_unit.members
        _, dependent = return_dependents(person, period, parameters)
        restored = dependent & ~person("is_tax_unit_dependent", period)
        count_dependents = tax_unit("tax_unit_dependents", period) + tax_unit.sum(
            restored
        )
        return tax.exemptions.dependent * count_dependents
