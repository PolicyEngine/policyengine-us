from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_joint_return_refund_only import (
    turns_down_federal_credit,
)


class wa_cascade_care_savings_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for Washington Cascade Care Savings"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/rcw/default.aspx?cite=43.71.110",
        "https://www.wahbexchange.org/content/dam/wahbe-assets/materials/collateral/cc/FinalPY2026CascadeCareSavingsPolicy_Combined.pdf#page=11",
        # Final PY2027 policy, Section 3(9): the Federal Poverty Level is the
        # measure specified in 26 U.S.C. 36B(d)(3)(B).
        "https://www.wahbexchange.org/content/dam/materials/communications/policy/2026/Final_PY_2027_Cascade_Care_Savings_Policy.pdf#page=2",
    )
    documentation = (
        "A tax unit is eligible for Cascade Care Savings when the program is "
        "in effect, household income (ACA MAGI per 26 U.S.C. 36B(d)(2)) is at "
        "or below 250% of the federal poverty line for the premium tax credit "
        "tax family (aca_fpg, the prior-year guideline), measured as the exact "
        "ratio (wa_cascade_care_savings_fpl_ratio) rather than the truncated "
        "aca_magi_fraction, and at "
        "least one member is "
        "a Cascade Care Savings enrollee (Group 1, eligible for the federal "
        "ACA premium tax credit; Group 2, enrolled outside the federal tax "
        "family or, from 2027, visa holders and qualifying asylum applicants "
        "such as work permit holders barred from the credit by status; or "
        "Group 3, lacking lawful presence and minimum "
        "essential coverage through Washington Apple Health Expansion or Apple "
        "Health for Kids). Section 4(1)(c) imposes only the 250% FPL upper "
        "bound; it sets no income floor. Washington residency is enforced "
        "by defined_for. Member eligibility tests the plan level. The model "
        "does not test whether the plan is a Cascade Care standard plan, "
        "some filing exclusions in Section 4(3), or the "
        "COFA Islander Premium Assistance test. Refugees, asylees and others "
        "losing the credit still get $0 through the status route (issue 9553)."
        " A couple reporting a refund-only joint return loses assistance only "
        "while the federal credit exists and the household has a positive "
        "advance credit to accept."
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.wa.wahbe.cascade_care_savings
        in_effect = p.in_effect
        # Section 4(1)(c) covers income "up to 250% of the Federal Poverty
        # Level". Test the exact ratio, not the truncated aca_magi_fraction:
        # truncation maps 250.00%-250.99% to 2.50, which would admit incomes
        # above 250%. The member amount reads the same ratio for the 200%
        # split, so the limit and the split use one income measure.
        fpl_ratio = tax_unit("wa_cascade_care_savings_fpl_ratio", period)
        income_eligible = fpl_ratio <= p.fpl_limit
        has_eligible_member = (
            add(tax_unit, period, ["wa_cascade_care_savings_member_eligible"]) > 0
        )
        # RCW 43.71.110(4)(a)(iv) and Section 4(1)(e): the household accepts
        # all advance credits for which it is eligible. A couple whose joint
        # return is reported as filed only for a refund accepts none.
        refund_only = turns_down_federal_credit(tax_unit, period, parameters)
        credit = tax_unit("aca_ptc_before_filing_gate", period)
        accepts_credit = ~(refund_only & (credit > 0))
        return in_effect & income_eligible & has_eligible_member & accepts_credit
