from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax.casualty_loss_from_declared_disaster import (
    filers_loss_from_declared_disaster,
)


class hi_casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Hawaii casualty loss deduction"
    unit = USD
    reference = (
        "https://files.hawaii.gov/tax/forms/2022/n11ins.pdf#page=18",
        "https://files.hawaii.gov/tax/forms/2022/n11ins.pdf#page=32",  # total itemized deduction worksheet
        # 2026 Form N-11 instructions, line 21e
        "https://files.hawaii.gov/tax/forms/2026/n11ins.pdf#page=21",
    )
    documentation = (
        "Hawaii follows the federal limit to declared disasters from 2026. A "
        "person who does not state casualty_loss_from_declared_disaster keeps "
        "the whole loss, because the loss may come from a disaster."
    )
    definition_period = YEAR
    defined_for = StateCode.HI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.casualty
        p_hi = parameters(period).gov.states.hi.tax.income.deductions.itemized
        # 5. casualty_loss_deduction: worksheet A-5
        # Through 2025 Hawaii did not
        #     (1) limit the personal casualty loss deduction for property losses (not used in connection with a trade or business
        #       or transaction entered into for profit)
        #     (2) waive the requirement that casualty losses from qualified disasters exceed 10% of adjusted gross income
        #       to be deductible, and that such losses must exceed $500.
        if p_hi.casualty_loss.declared_disasters_only:
            loss = filers_loss_from_declared_disaster(
                tax_unit, period, count_if_not_stated=True
            )
        else:
            # A dependent's loss belongs on the dependent's own return.
            loss = tax_unit_non_dep_add(tax_unit, period, ["casualty_loss"])
        # Each casualty less $100, once per return: the model has one loss
        # amount per person, not separate casualties.
        reduced_loss = max_(loss - p.per_casualty_reduction, 0)
        hi_agi = tax_unit("hi_agi", period)
        casualty_agi_amount = max_(0, p.floor * hi_agi)
        return max_(reduced_loss - casualty_agi_amount, 0)
