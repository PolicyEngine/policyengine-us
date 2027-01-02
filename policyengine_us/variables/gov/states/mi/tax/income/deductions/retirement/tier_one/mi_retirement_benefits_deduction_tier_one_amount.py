from policyengine_us.model_api import *


class mi_retirement_benefits_deduction_tier_one_amount(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan retirement benefits deduction amount for tier one, regardless of eligiblity"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.legislature.mi.gov/Laws/MCL?objectName=mcl-206-30",  # (1)(f)
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/BOOK_MI-1040.pdf#page=17",
        "https://web.archive.org/web/20250202214915/https://www.michigan.gov/taxes/iit/retirement-and-pension-benefits",
        "https://www.michigan.gov/taxes/-/media/Project/Websites/taxes/Forms/IIT/TY2022/4884.pdf#page=2",
    )
    defined_for = StateCode.MI

    # This file computes the Michigan Tier one retirement benefits deduction, regardless
    # of the eligibility, as the amount will be needed for the computation of the tier three
    # retirement benefits deduction
    def formula(tax_unit, period, parameters):
        # Modeled after 2022 MICHIGAN Pension Schedule (Form 4884) Section A
        p = parameters(period).gov.states.mi.tax.income.deductions.retirement_benefits
        filing_status = tax_unit("filing_status", period)

        # Line 9
        private_cap = p.tier_one.amount[filing_status]
        person = tax_unit.members
        # "Recipients born before 1946 may subtract all qualifying retirement and
        # pension benefits received from federal or Michigan public sources"
        # all public benefits can be deducted
        # Line 10
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        military_retirement_pay = (
            person("mi_military_retirement_subtraction", period) * is_head_or_spouse
        )

        total_military_retirement_pay = tax_unit.sum(military_retirement_pay)
        # the cap is reduced by the amount of military retirement pay
        # Line 11
        reduced_private_cap = max_(private_cap - total_military_retirement_pay, 0)
        # Line 12
        public_benefits = (
            person("taxable_public_pension_income", period) * is_head_or_spouse
        )
        total_public_benefit = tax_unit.sum(public_benefits)

        # If your public retirement benefits are greater than the maximum amount,
        # you are not entitled to claim an additional subtraction for private pensions.
        # Line 13
        reduced_private_cap_reduced_by_public_benefits = max_(
            reduced_private_cap - total_public_benefit, 0
        )
        # Line 14
        p_irs = parameters(period).gov.irs.income.exemption.traditional_distribution
        # Under MCL 206.30(1)(f)(iv)(B)(II) & (8)(a)(ii), individual retirement account
        # distributions qualify after age 59½ or in the case of disability.
        # Exceptions for death and IRC § 72(t)(2)(A)(iv) periodic payments are unmodeled.
        ira_eligible = (person("age", period) >= p_irs.age_threshold) | person(
            "is_disabled", period
        )
        ira_sources = [
            s
            for s in p.private_retirement_sources
            if s
            in {
                "taxable_ira_distributions",
                "taxable_roth_conversions",
                "taxable_sep_distributions",
            }
        ]
        pension_sources = [
            s for s in p.private_retirement_sources if s not in ira_sources
        ]
        # A pension entered only as the total counts as private, within the cap.
        # The other Michigan retirement deductions already count that total.
        unallocated = max_(
            0,
            person("taxable_pension_income", period)
            - (
                person("taxable_public_pension_income", period)
                + person("taxable_private_pension_income", period)
            ),
        )
        uncapped_private_benefits = (
            add(person, period, pension_sources)
            + add(person, period, ira_sources) * ira_eligible
            + unallocated
        ) * is_head_or_spouse
        total_uncapped_private_benefits = tax_unit.sum(uncapped_private_benefits)
        # Line 15
        capped_private_benefits = min_(
            reduced_private_cap_reduced_by_public_benefits,
            total_uncapped_private_benefits,
        )
        # Line 16
        return capped_private_benefits + total_public_benefit
