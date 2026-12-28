from policyengine_us.model_api import *
from policyengine_us.variables.household.expense.childcare.pre_subsidy_childcare_expenses import (
    covered_children_charges,
)


class co_low_income_cdcc(Variable):
    value_type = float
    entity = TaxUnit
    label = "Colorado Low-income Child Care Expenses Credit"
    unit = USD
    reference = (
        "https://law.justia.com/codes/colorado/title-39/specific-taxes/income-tax/article-22/part-1/section-39-22-119-5/",
        "https://tax.colorado.gov/sites/tax/files/documents/DR_104_Book_2022.pdf#page=46",
    )
    definition_period = YEAR
    defined_for = "co_low_income_cdcc_eligible"

    def formula(tax_unit, period, parameters):
        # follow 2022 DR 0347 form and its instructions (in Book cited above):
        p = parameters(period).gov.states.co.tax.income.credits
        # estimate care expenses for just children
        care_expenses = tax_unit("tax_unit_childcare_expenses", period)
        age = tax_unit.members("age", period)
        eligible_kid = age < p.cdcc.low_income.child_age_threshold
        eligible_kids = tax_unit.sum(eligible_kid)
        # Estimate by child count only when individual charges are uncertain.
        # Adult care has a separate input.
        total_children = add(tax_unit, period, ["is_child"])
        eligible_kid_ratio = np.zeros_like(total_children, dtype=float)
        mask = total_children > 0
        eligible_kid_ratio[mask] = eligible_kids[mask] / total_children[mask]
        charges, settled = covered_children_charges(
            tax_unit, period, eligible_kid, p.cdcc.low_income.child_age_threshold
        )
        kid_expenses = where(
            settled, tax_unit.sum(charges), care_expenses * eligible_kid_ratio
        )
        capped_kid_expenses = min_(  # Line 3
            kid_expenses, tax_unit("min_head_spouse_earned", period)
        )
        # calculate capped credit amount
        credit = p.cdcc.low_income.rate * capped_kid_expenses  # Line 11
        cap = p.cdcc.low_income.max_amount.calc(eligible_kids)  # Table A
        return min_(credit, cap)  # Line 12
