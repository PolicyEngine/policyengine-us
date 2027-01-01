from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.tax.income.deductions.retirement.mi_pension_benefit import (
    missing_pension,
)


class mi_retirement_benefits_deduction_tier_three_ss_exempt_retired(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan retired tier three retirement benefits deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",  # (9)(c)
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=21",
        "https://web.archive.org/web/20250202214915/https://www.michigan.gov/taxes/iit/retirement-and-pension-benefits",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/4884.pdf",
        # 2025 MI-1040 booklet: Form 4884 Section B instructions (page 21) and Worksheet 3.1 (page 24)
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf#page=21",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2025/MI-1040-Book.pdf#page=24",
    )
    defined_for = "mi_retirement_benefits_deduction_tier_three_eligible"

    def formula(tax_unit, period, parameters):
        p_all = parameters(
            period
        ).gov.states.mi.tax.income.deductions.retirement_benefits
        p = p_all.tier_three.ss_exempt.retired
        # Recipients should received retirement benefits from SSA exempt employment
        # and were retired before qualifying year
        ss_retired_eligible_people = tax_unit(
            "mi_retirement_benefits_deduction_tier_three_ss_exempt_retired_eligible_people",
            period,
        )

        filing_status = tax_unit("filing_status", period)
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
            for s in p_all.sources
            if s
            in {
                "taxable_ira_distributions",
                "taxable_roth_conversions",
                "taxable_sep_distributions",
            }
        ]
        pension_sources = [s for s in p_all.sources if s not in ira_sources]
        uncapped_pension_income = (
            add(person, period, pension_sources)
            + add(person, period, ira_sources) * ira_eligible
        )
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)

        # Where one or two people in the household qualify determines the amount of deduction
        # Line 11 & 12
        cap = select(
            [ss_retired_eligible_people == 1, ss_retired_eligible_people > 1],
            [
                p.single_qualifying_amount[filing_status],
                p.both_qualifying_amount[filing_status],
            ],
            default=0,
        )
        uncapped_head_or_spouse_pension = tax_unit.sum(
            uncapped_pension_income * is_head_or_spouse
        )

        # Modeled after Worksheet 3 for Filers with Taxable Railroad Retirement Benefits or
        # Qualifying Retirement and Pension Benefits from Service in the U.S. Armed Forces or
        # Michigan National Guard and Completing Section B of Form 4884

        # If a filer is recieving military retirement pay, the calculation includes the smaller of
        # the tier one or tier three deduction amount
        # Worksheet 3.1 counts only military retirement income on the filer's Schedule 1, line 11,
        # which excludes a dependent's pay (not in the filer's AGI).
        military_pay = (
            person("mi_military_retirement_subtraction", period) * is_head_or_spouse
        )
        military_retirement_pay_eligible = tax_unit.sum(military_pay) > 0
        # Line 8
        tier_one_amount = tax_unit(
            "mi_retirement_benefits_deduction_tier_one_amount",
            period,
        )
        # Line 10
        smaller_of_cap_or_tier_one_amount = min_(cap, tier_one_amount)

        eligible_deduction = where(
            military_retirement_pay_eligible,
            smaller_of_cap_or_tier_one_amount,
            cap,
        )
        # A pension missing from the income above uses up the cap first.
        eligible_deduction = max_(
            0, eligible_deduction - missing_pension(tax_unit, period)
        )
        # Line 17
        return min_(uncapped_head_or_spouse_pension, eligible_deduction)
