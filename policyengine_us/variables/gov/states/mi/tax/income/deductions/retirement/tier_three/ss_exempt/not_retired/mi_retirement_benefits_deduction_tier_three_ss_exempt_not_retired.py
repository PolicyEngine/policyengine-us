from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.tax.income.deductions.retirement.mi_pension_benefit import (
    missing_pension,
)


class mi_retirement_benefits_deduction_tier_three_ss_exempt_not_retired(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan non-retired tier three retirement benefits deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",  # (9)(d)
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=17",
        "https://web.archive.org/web/20250202214915/https://www.michigan.gov/taxes/iit/retirement-and-pension-benefits",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/4884.pdf",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/Form-4884-Section-C-worksheet.pdf",
        # 2025 MI-1040 booklet: Form 4884 line 18 instructions (page 22) and Worksheet 3.2 (page 24)
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf#page=22",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf#page=24",
    )
    defined_for = "mi_retirement_benefits_deduction_tier_three_eligible"

    def formula(tax_unit, period, parameters):
        # Modeled after 2022 Michigan Pension Schedule (Form 4884) Section C
        p = parameters(period).gov.states.mi.tax.income.deductions.retirement_benefits
        #  Recipients should receive retirement benefits from employment exempt from Social Security
        eligible_people = tax_unit(
            "mi_retirement_benefits_deduction_tier_three_ss_exempt_not_retired_eligible_people",
            period,
        )

        person = tax_unit.members
        p_irs = parameters(period).gov.irs.income.exemption.traditional_distribution
        # Under MCL 206.30(8)(a)(ii), individual retirement account distributions
        # qualify if made after age 59½, or in the case of disability.
        # Exceptions for death and IRC § 72(t)(2)(A)(iv) periodic payments are unmodeled.
        ira_eligible = (person("age", period) >= p_irs.age_threshold) | person(
            "is_disabled", period
        )
        ira_sources = [
            s
            for s in p.sources
            if s
            in {
                "taxable_ira_distributions",
                "taxable_roth_conversions",
                "taxable_sep_distributions",
            }
        ]
        pension_sources = [s for s in p.sources if s not in ira_sources]
        uncapped_pension_income = (
            add(person, period, pension_sources)
            + add(person, period, ira_sources) * ira_eligible
        )
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        # Head and spouse both are eligible to receive an equal deduction amount
        cap = p.tier_three.ss_exempt.not_retired.amount * eligible_people  # Line 9
        uncapped_head_or_spouse_pension = tax_unit.sum(
            uncapped_pension_income * is_head_or_spouse
        )

        # If a filer is recieving military retirement pay, the calculation includes the smaller of
        # the tier one or tier three deduction amount
        # Worksheet 3.2 counts only military retirement income on the filer's Schedule 1, line 11,
        # which excludes a dependent's pay (not in the filer's AGI).
        military_pay = (
            person("mi_military_retirement_subtraction", period) * is_head_or_spouse
        )
        military_retirement_pay_received = tax_unit.sum(military_pay) > 0
        # Line 8
        tier_one_amount = tax_unit(
            "mi_retirement_benefits_deduction_tier_one_amount",
            period,
        )
        # Line 10
        smaller_of_cap_or_tier_one_amount = min_(cap, tier_one_amount)

        eligible_deduction = where(
            military_retirement_pay_received,
            smaller_of_cap_or_tier_one_amount,
            cap,
        )
        # A pension missing from the income above uses up the cap first.
        eligible_deduction = max_(
            0, eligible_deduction - missing_pension(tax_unit, period)
        )
        # Line 18
        tier_three_ss_exempt_not_retired = min_(
            uncapped_head_or_spouse_pension, eligible_deduction
        )
        # Worksheet 3.3: Retirement and Pension Benefits Subtraction for Section D of Form 4884
        if p.expanded.availability:
            expanded_retirement_benefits_deduction = tax_unit(
                "mi_expanded_retirement_benefits_deduction",
                period,
            )
            return max_(
                tier_three_ss_exempt_not_retired,
                expanded_retirement_benefits_deduction,
            )
        else:
            return tier_three_ss_exempt_not_retired
