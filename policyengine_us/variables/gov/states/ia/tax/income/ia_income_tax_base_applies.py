from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.tax.income._separate_filers import (
    separate_filers,
)


def _has_member_in_iowa(tax_unit, period):
    return tax_unit.any(tax_unit.members.household("IA", period))


class ia_income_tax_base_applies(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Whether Iowa needs the tax unit's income from all sources"
    definition_period = YEAR
    reference = "https://www.legis.iowa.gov/docs/code/2025/422.5.pdf#page=1"

    def formula(tax_unit, period, parameters):
        return _has_member_in_iowa(tax_unit, period)

    def formula_2023(tax_unit, period, parameters):
        in_iowa = _has_member_in_iowa(tax_unit, period)
        # Iowa also needs the income and tax of a linked spouse's separate return.
        _, spouse = separate_filers(tax_unit, period)
        return in_iowa | in_iowa[spouse]
