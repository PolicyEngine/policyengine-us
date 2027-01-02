from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


class mt_taxable_social_security_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana taxable social security benefits for joint filers"
    defined_for = StateCode.MT
    definition_period = YEAR
    reference = (
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2021_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=6",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=5",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.social_security.amount
        p_irs = parameters(period).gov.irs.social_security.taxability.rate
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # Joint filers run the Taxable Social Security Benefits Schedule once
        # in a single column, combining both spouses' lines 1-9 and applying
        # the joint base amounts once (Form 2, page 6). Only head and spouse
        # benefits, tax-exempt interest, adjustments and subtractions belong on
        # the spouses' return (IRS Pub 915, p. 5).
        # line 1 total net SS amount (floored at 0 after netting repayments; IRS Pub 915 p. 15)
        social_security = max_(
            0, tax_unit.sum(person("social_security", period) * head_or_spouse)
        )
        # line 2 SS multiplied by the base rate
        social_security_benefits_fraction = social_security * p_irs.base.benefit_cap
        # line 3: irs_gross_income - taxable_social_security
        gross_income = add(tax_unit, period, ["irs_gross_income"])
        taxable_ss = add(tax_unit, period, ["taxable_social_security"])
        reduced_gross_income = max_(gross_income - taxable_ss, 0)
        # line 5: tax exempt interest income
        tax_exempt_interest_income = tax_unit.sum(
            person("tax_exempt_interest_income", period) * head_or_spouse
        )
        # line 6: Sum of line 2, 3, 4, 5
        income_increased_by_ss_and_interest = (
            social_security_benefits_fraction
            + reduced_gross_income
            + tax_exempt_interest_income
        )
        # line 7: Remove the student loans from the above the line deductions
        ald_less_student_loan = tax_unit_non_dep_add(
            tax_unit, period, ["mt_applicable_ald_deductions"]
        ) - tax_unit_non_dep_add(tax_unit, period, ["student_loan_interest_ald"])
        # line 8: Montana subtractions + ald
        # Subtractions Schedule line 35 includes the partial pension, annuity,
        # and IRA income exemption (line 34) and uses the joint 529 tuition
        # subtraction election (matching mt_agi_joint; former MCA
        # 15-30-2110(11)(a)).
        sim = tax_unit.simulation
        subtractions = tax_unit.sum(person("mt_subtractions", period) * head_or_spouse)
        subtraction_list = parameters(period).gov.states.mt.tax.income.subtractions
        if (
            "mt_tuition_subtraction_person" in subtraction_list.subtractions
            and not has_input_for_period(sim, "mt_subtractions", period)
            and not reform_changed_variable(
                sim.tax_benefit_system, "mt_subtractions", period
            )
        ):
            subtractions = (
                subtractions
                + tax_unit("mt_tuition_subtraction", period)
                - tax_unit.sum(
                    person("mt_tuition_subtraction_person", period) * head_or_spouse
                )
            )
        subtractions = subtractions + tax_unit("mt_pension_exemption_joint", period)
        # One return deducts its losses up to the joint limit, so take back
        # what the separate columns leave out (mt_loss_ald_reallocation).
        left_out = tax_unit.sum(
            person("mt_loss_ald_reallocation", period) * head_or_spouse
        )
        increased_subtractions = subtractions + ald_less_student_loan + left_out
        # line 9: line 6 - line 8, if line 8 >= line 6, return 0
        income_reduced_by_subtractions = max_(
            0, income_increased_by_ss_and_interest - increased_subtractions
        )
        # line 10: joint base amount applied once
        filing_status = tax_unit("filing_status", period)
        threshold_amount = p.lower[filing_status]
        # line 11: line 9 - line 10
        income_reduced_by_subtractions_and_threshold = max_(
            0, income_reduced_by_subtractions - threshold_amount
        )
        # line 12: joint span applied once
        amount_lower = p.upper[filing_status] - p.lower[filing_status]
        # line 13: line 11 - line 12
        minimum_tax_threshold = max_(
            0, income_reduced_by_subtractions_and_threshold - amount_lower
        )
        # line 14 & 15
        capped_reduced_income = min_(
            income_reduced_by_subtractions_and_threshold, amount_lower
        )
        minimum_tax_threshold_fraction = capped_reduced_income * p_irs.base.excess
        # line 16
        smaller_fraction = min_(
            minimum_tax_threshold_fraction, social_security_benefits_fraction
        )
        # line 17 & 18: line_13 * 0.85 + line_16
        adjusted_tax_amount = (
            minimum_tax_threshold * p_irs.additional.benefit_cap + smaller_fraction
        )
        # line 19: line_1 * 0.85
        adjusted_taxable_amount = social_security * p_irs.additional.excess
        # line 20
        return min_(adjusted_taxable_amount, adjusted_tax_amount)

    def formula_2024(tax_unit, period, parameters):
        return tax_unit("tax_unit_taxable_social_security", period)
