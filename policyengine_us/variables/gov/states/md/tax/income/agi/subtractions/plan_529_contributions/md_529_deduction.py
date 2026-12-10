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
        beneficiaries = add(tax_unit, period, ["count_529_contribution_beneficiaries"])
        filing_status = tax_unit("filing_status", period)
        cap = p.cap[filing_status] * max_(beneficiaries, 1)
        aggregate_deduction = min_(contributions, cap)

        # Section 10-208(o)(3) applies the per-beneficiary cap separately to each spouse.
        members = tax_unit.members
        member_contributions = members("investment_in_529_plan_indv", period)
        member_beneficiaries = members("count_529_contribution_beneficiaries", period)
        member_cap = p.cap.SINGLE * max_(member_beneficiaries, 1)
        is_filer = members("is_tax_unit_head_or_spouse", period)
        per_contributor_deduction = tax_unit.sum(
            where(is_filer, min_(member_contributions, member_cap), 0)
        )

        # Use the aggregate estimate when the total lacks a complete contributor breakdown.
        # A sub-half-cent tolerance absorbs float32 summation differences while rejecting a
        # reported aggregate that differs from the member breakdown by a cent.
        has_breakdown = np.isclose(
            tax_unit.sum(member_contributions),
            contributions,
            rtol=0,
            atol=0.0049,
        )
        is_joint = filing_status == filing_status.possible_values.JOINT
        return where(
            is_joint & has_breakdown,
            min_(aggregate_deduction, per_contributor_deduction),
            aggregate_deduction,
        )
