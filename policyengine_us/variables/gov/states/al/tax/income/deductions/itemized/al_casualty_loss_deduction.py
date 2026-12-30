from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax.casualty_loss_from_declared_disaster import (
    filers_loss_from_declared_disaster,
)


class al_casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Alabama casualty loss deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Alabama follows the federal limit to declared disasters from 2018. A "
        "person who does not state casualty_loss_from_declared_disaster keeps "
        "the whole loss, because the loss may come from a disaster."
    )
    reference = (
        # 2025 and 2021 Form 40 booklets, Schedule A lines 19a to 19c
        "https://www.revenue.alabama.gov/wp-content/uploads/2026/01/25f40bk.pdf#page=20",
        "https://www.revenue.alabama.gov/wp-content/uploads/2022/06/21f40bk.pdf#page=20",
        # Department of Revenue: 26 U.S.C. 165(h)(5) is "Tied to Federal: Yes"
        "https://www.revenue.alabama.gov/wp-content/uploads/2025/11/OBBBA-Executive-Summary_FinalwAppendixA_10.31.25.pdf#page=8",
    )
    defined_for = StateCode.AL

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.casualty
        if p.active:
            loss = tax_unit_non_dep_add(tax_unit, period, ["casualty_loss"])
        else:
            # Line 19a takes the loss from federal Form 4684, which counts only
            # losses from declared disasters from 2018.
            loss = filers_loss_from_declared_disaster(
                tax_unit, period, count_if_not_stated=True
            )
        # Form 4684 line 11, once per return: the model has one loss amount
        # per person, not separate casualties.
        reduced_loss = max_(loss - p.per_casualty_reduction, 0)
        # Line 19b: 10% of Alabama adjusted gross income. A negative income
        # gives no floor and adds nothing to the loss.
        al_agi = max_(tax_unit("al_agi", period), 0)
        return max_(reduced_loss - al_agi * p.floor, 0)
