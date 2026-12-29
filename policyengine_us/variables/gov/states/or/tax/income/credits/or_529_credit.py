from policyengine_us.model_api import *
from policyengine_us.variables.household.income.tax_unit.spouse_separate_adjusted_gross_income import (
    separate_spouse_amount,
)


class or_529_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oregon 529 plan contribution credit"
    unit = USD
    definition_period = YEAR
    reference = (
        # ORS 315.650
        "https://www.oregonlegislature.gov/bills_laws/ors/ors315.html",
        "https://www.oregon.gov/dor/forms/FormsPubs/publication-or-17_101-431_2025.pdf#page=119",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states["or"].tax.income.credits.plan_529
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        agi = tax_unit("adjusted_gross_income", period)
        spouse_agi = where(
            separate, tax_unit("spouse_separate_adjusted_gross_income", period), 0
        )
        percentage = p.percentage.calc(agi + spouse_agi, right=True)
        individual_credit = min_(
            p.max_credit[filing_status], percentage * contributions
        )
        if not separate.any():
            return individual_credit

        # ORS 315.650(8) splits the joint credit by AGI. Use nonnegative
        # shares and split equally when neither spouse has positive AGI.
        positive_agi = max_(agi, 0)
        total_positive = positive_agi + max_(spouse_agi, 0)
        share = np.divide(
            positive_agi,
            total_positive,
            out=np.full_like(positive_agi, 0.5),
            where=total_positive > 0,
        )
        linked, other_contributions = separate_spouse_amount(
            tax_unit, period, separate, contributions
        )
        joint_max = p.max_credit.JOINT
        joint_credit = min_(
            joint_max, percentage * (contributions + other_contributions)
        )
        # Without the spouse's return, use the reported contribution and
        # the nonjoint maximum, bounded by the filer's share of the joint cap.
        estimated_credit = min_(individual_credit, share * joint_max)
        separate_credit = where(linked, share * joint_credit, estimated_credit)
        return where(separate, separate_credit, individual_credit)
