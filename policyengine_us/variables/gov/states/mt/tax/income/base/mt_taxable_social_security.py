from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


class mt_taxable_social_security(Variable):
    value_type = float
    entity = Person
    label = "Montana taxable social security benefits"
    defined_for = StateCode.MT
    definition_period = YEAR
    reference = (
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2021_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=6",
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2024_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.social_security.amount
        p_irs = parameters(period).gov.irs.social_security.taxability.rate
        # Compute the amount based on the schedule in Montana tax form.
        # line 1 total net SS amount
        social_security = person("social_security", period)
        # Line 2 SS multiplied by the base rate
        social_security_benefits_fraction = social_security * p_irs.base.benefit_cap
        # line 3: irs_gross_income - taxable_social_security
        taxable_ss = person("taxable_social_security", period)
        gross_income = person("irs_gross_income", period)
        reduced_gross_income = max_(gross_income - taxable_ss, 0)
        # line 4: Additions Schedule line 15 - Additions Schedule line 3
        # Interest and mutual fund dividends from state, county, or municipal bonds
        # from other states - not included
        # line 5: tax exempt interest income
        tax_exempt_interest_income = person("tax_exempt_interest_income", period)
        # line 6: Sum of line 2, 3, 4, 5
        income_increased_by_ss_and_interest = (
            social_security_benefits_fraction
            + reduced_gross_income
            + tax_exempt_interest_income
        )
        # line 7: Remove the student loans from the above the line deductions
        ald_less_student_loan = person("mt_applicable_ald_deductions", period) - person(
            "student_loan_interest_ald", period
        )
        # Line 8 - Montana subtractions + ald
        # Subtractions Schedule line 35 includes the partial pension, annuity,
        # and IRA income exemption (line 34).
        subtractions = person("mt_subtractions", period) + person(
            "mt_pension_exemption_indiv", period
        )
        subtraction_list = parameters(period).gov.states.mt.tax.income.subtractions
        if (
            "mt_interest_exemption_person" in subtraction_list.subtractions
            and not has_input_for_period(
                person.simulation, "mt_interest_exemption_person", period
            )
            and not reform_changed_variable(
                person.simulation.tax_benefit_system,
                "mt_interest_exemption_person",
                period,
            )
        ):
            # On a separate return, each spouse's senior interest exemption
            # depends only on their own age and own interest (Form 2 Line 3).
            subtractions = (
                subtractions
                + person("mt_interest_exemption_indiv", period)
                - person("mt_interest_exemption_person", period)
            )
        increased_subtractions = subtractions + ald_less_student_loan
        # line 9: line 6 -line 8, if line 8 >= line 6, return 0
        income_reduced_by_subtractions = max_(
            0, income_increased_by_ss_and_interest - increased_subtractions
        )
        # line 10: get amount based on filing status
        filing_status = person.tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        # Montana's Taxable Social Security Benefits Schedule computes married
        # taxpayers in separate columns, applying half the joint base amounts
        # to each spouse's column (Form 2, page 6, lines 10 and 12: married
        # filing separately enters $16,000/$6,000 in columns A and B). Map
        # joint filers to the married-filing-separately thresholds so the base
        # amounts are applied once per couple rather than in full per spouse.
        uses_separate_threshold = filing_status == statuses.JOINT
        lower_amount = where(
            uses_separate_threshold,
            p.lower["SEPARATE"],
            p.lower[filing_status],
        )
        upper_amount = where(
            uses_separate_threshold,
            p.upper["SEPARATE"],
            p.upper[filing_status],
        )
        threshold_amount = lower_amount
        # line 11: line 9 - line 10 (income_reduced_by_subtractions - threshold_amount)
        income_reduced_by_subtractions_and_threshold = max_(
            0, income_reduced_by_subtractions - threshold_amount
        )
        # line 12: get amount based on filing status
        amount_lower = upper_amount - lower_amount
        # lien 13: line 11 - line 12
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
        # line 17 & 18 ## line_13*0.85 + line_16
        adjusted_tax_amount = (
            minimum_tax_threshold * p_irs.additional.benefit_cap + smaller_fraction
        )
        # line 19 ## line_1*0.85
        adjusted_taxable_amount = social_security * p_irs.additional.excess
        # line 20
        return min_(adjusted_taxable_amount, adjusted_tax_amount)

    def formula_2024(person, period, parameters):
        return person("taxable_social_security", period)
