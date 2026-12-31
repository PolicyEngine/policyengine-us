from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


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

        person = tax_unit.members
        qualifying = person("is_eitc_qualifying_child", period) & person(
            "eitc_identification_accepted", period
        )
        other = person("is_child_dependent", period) & ~qualifying
        # A child who is only counted, without a person's age or other facts,
        # keeps the rate for a qualifying child.
        children = max_(
            tax_unit("tax_unit_child_dependents", period) - tax_unit.sum(other),
            tax_unit.sum(qualifying),
        )
        # One return's entered count leaves the others' at zero.
        entered = reported(tax_unit, "eitc_child_count", period)
        count = where(entered, tax_unit("eitc_child_count", period), children)
        return federal_eitc * p.enhanced_structure.rate.calc(count)
