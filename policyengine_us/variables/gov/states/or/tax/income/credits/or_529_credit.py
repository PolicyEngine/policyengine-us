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
        if not p.in_effect:
            return 0
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        separate = filing_status == filing_status.possible_values.SEPARATE
        agi = tax_unit("adjusted_gross_income", period)
        # A supplied spouse AGI on an unrelated return can leave zeros for
        # the rest of the population. Prefer the linked return when present.
        linked, reported_agi = separate_spouse_amount(tax_unit, period, separate, agi)
        spouse_agi = where(
            linked,
            reported_agi,
            tax_unit("spouse_separate_adjusted_gross_income", period),
        )
        combined_agi = agi + where(separate, spouse_agi, 0)
        percentage = p.percentage.calc(combined_agi, right=True)
        credit = percentage * contributions
        individual_credit = min_(p.max_credit[filing_status], credit)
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
        _, other_contributions = separate_spouse_amount(
            tax_unit, period, separate, contributions
        )
        joint_max = p.max_credit.JOINT
        joint_credit = min_(
            joint_max, percentage * (contributions + other_contributions)
        )
        # Without the spouse's return, estimate from the known contribution.
        # The AGI share of the joint maximum still applies, even above half.
        estimated_credit = min_(credit, share * joint_max)
        separate_credit = where(linked, share * joint_credit, estimated_credit)
        return where(separate, separate_credit, individual_credit)
