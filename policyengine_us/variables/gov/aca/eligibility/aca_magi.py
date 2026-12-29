from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_magi import (
    household_energy_relief,
    magi_household_income,
    signed_magi_household_income,
)


class aca_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "ACA-related modified AGI for this tax unit"
    definition_period = YEAR
    unit = USD
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/36B#d_2",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#e_1",
    )
    documentation = (
        "Household income for the premium tax credit (IRC 36B(d)(2), 26 CFR "
        "1.36B-1(e)(1)): the taxpayer's modified AGI, both spouses' on a "
        "joint return, plus the modified AGI of other tax family members "
        "required to file. Use medicaid_magi unless a dependent falls outside "
        "the tax family. Exclude that dependent before flooring the total at "
        "zero. Then add the Alaska energy relief that medicaid_magi leaves "
        "out, for the filers and for each dependent in the tax family who "
        "must file. A supplied medicaid_magi should leave that relief out too. "
        "It doesn't carry over where a dependent falls outside the tax family, "
        "so supply aca_magi itself there."
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        dependent = ~person("is_aca_filer", period)
        family = person("is_aca_tax_family_member", period)
        needs_exclusion = tax_unit.any(dependent & ~family)
        income = tax_unit("medicaid_magi", period)
        if needs_exclusion.any():
            income = where(
                needs_exclusion,
                magi_household_income(tax_unit, period, parameters, family),
                income,
            )

        # The year's modified AGI includes Alaska's one-time energy relief.
        relief = household_energy_relief(tax_unit, period, parameters, family)
        if not relief.any():
            return income
        # At the zero floor, a loss may first absorb some or all of the relief.
        signed_income = signed_magi_household_income(
            tax_unit, period, parameters, family
        )
        above_zero = min_(relief, max_(0, signed_income + relief))
        return income + where(income > 0, relief, above_zero)
