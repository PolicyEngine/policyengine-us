from policyengine_us.model_api import *


class md_529_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Maryland 529 plan contribution subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=gtg&section=10-208",
        "https://www.marylandcomptroller.gov/content/dam/mdcomp/tax/instructions/2025/resident-booklet.pdf#page=17",
    )
    defined_for = StateCode.MD

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.md.tax.income.agi.subtractions.plan_529_contributions
        contributions = tax_unit("investment_in_529_plan", period)
        filing_status = tax_unit("filing_status", period)
        members = tax_unit.members
        member_contributions = members("investment_in_529_plan_indv", period)
        member_beneficiaries = members("count_529_contribution_beneficiaries", period)
        is_filer = members("is_tax_unit_head_or_spouse", period)

        # Section 10-208(o)(2)(i): the subtraction includes the amount contributed
        # by an account holder or a contributor, so a dependent's own contribution
        # belongs on the dependent's return. Leave it out of this return's total.
        own_contributions = max_(
            contributions - tax_unit.sum(where(is_filer, 0, member_contributions)), 0
        )
        # Beneficiaries are counted per contributor, so only the filers' count.
        beneficiaries = tax_unit.sum(where(is_filer, member_beneficiaries, 0))
        cap = p.cap[filing_status] * max_(beneficiaries, 1)
        aggregate_deduction = min_(own_contributions, cap)

        # Section 10-208(o)(3) applies the per-beneficiary cap separately to each spouse.
        member_cap = p.cap.SINGLE * max_(member_beneficiaries, 1)
        per_contributor_deduction = tax_unit.sum(
            where(is_filer, min_(member_contributions, member_cap), 0)
        )

        # Amounts are stored as float32, whose steps exceed half a cent from
        # $65,536 onward. The filers' sum matches their own total within $0.0049
        # or one step at the return's total, whichever is larger.
        has_breakdown = np.isclose(
            tax_unit.sum(where(is_filer, member_contributions, 0)),
            own_contributions,
            rtol=0,
            atol=max_(0.0049, np.spacing(contributions)),
        )
        is_joint = filing_status == filing_status.possible_values.JOINT
        return where(
            is_joint & has_breakdown,
            min_(aggregate_deduction, per_contributor_deduction),
            aggregate_deduction,
        )
