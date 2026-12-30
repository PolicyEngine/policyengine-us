from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.tax.casualty_loss_from_declared_disaster import (
    filers_loss_from_declared_disaster,
)


class casualty_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Casualty loss deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The model has one loss amount per person, so it treats a return's "
        "losses as one casualty and takes the reduction off once."
    )
    reference = (
        # 26 U.S.C. 165(h)(1), (2)(A), (4)(B) and (5)
        "https://www.law.cornell.edu/uscode/text/26/165#h",
        # 2021 Form 4684, lines 10 to 18
        "https://www.irs.gov/pub/irs-prior/f4684--2021.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.casualty
        if p.active:
            # A dependent's loss belongs on the dependent's own return.
            loss = tax_unit_non_dep_add(tax_unit, period, ["casualty_loss"])
        else:
            # 165(h)(5): from 2018 only a loss from a declared disaster counts.
            # Without a stated amount the federal deduction stays zero.
            loss = filers_loss_from_declared_disaster(
                tax_unit, period, count_if_not_stated=False
            )
        # 165(h)(1) and (h)(4)(B): a joint return takes the reduction off once
        # per casualty, before the income floor of (h)(2)(A).
        reduced_loss = max_(loss - p.per_casualty_reduction, 0)
        positive_agi = tax_unit("positive_agi", period)
        return max_(reduced_loss - positive_agi * p.floor, 0)
