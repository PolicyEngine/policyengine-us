from policyengine_us.model_api import *


class me_sales_tax_fairness_credit(Variable):
    value_type = float
    entity = TaxUnit
    unit = USD
    label = "Maine sales tax fairness credit"
    definition_period = YEAR
    reference = (
        "https://legislature.maine.gov/statutes/36/title36sec5213-A.html",
        "https://legislature.maine.gov/statutes/36/title36sec5403.html",
    )
    defined_for = "me_sales_tax_fairness_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.me.tax.income.credits.fairness.sales_tax
        children = tax_unit("me_fairness_credit_qualifying_children", period)
        filing_status = tax_unit("filing_status", period)
        status = filing_status.possible_values
        joint = (filing_status == status.JOINT) | (
            filing_status == status.SURVIVING_SPOUSE
        )
        head = filing_status == status.HEAD_OF_HOUSEHOLD
        # Section 5213-A(1)(A-1)(2) requires one more dependent for heads
        # of household to reach each of the two higher credit amounts.
        unrounded_credit = select(
            [
                (joint & (children == 1)) | (head & (children == 2)),
                (joint & (children >= 2)) | (head & (children >= 3)),
            ],
            [p.amount.with_dependents.lower, p.amount.with_dependents.higher],
            default=p.amount.base[filing_status],
        )
        # Section 5403(5)(A) rounds the full inflation-adjusted credit
        # down to a multiple of $5 before the income phase-out.
        max_credit = np.floor(unrounded_credit / 5) * 5
        reduction_start = p.reduction.start[filing_status]
        increment = p.reduction.increment[filing_status]
        reduction_per_increment = p.reduction.amount[filing_status]
        income = tax_unit("me_sales_and_property_tax_fairness_credit_income", period)
        excess = max_(income - reduction_start, 0)
        # Increment should never be zero, but if it is, we assume the number
        # of increments is 0 to avoid a divide-by-zero warning.
        increments = np.zeros_like(increment)
        mask = increment != 0
        increments[mask] = np.ceil(excess[mask] / increment[mask])
        reduction = increments * reduction_per_increment
        return max_(max_credit - reduction, 0)
