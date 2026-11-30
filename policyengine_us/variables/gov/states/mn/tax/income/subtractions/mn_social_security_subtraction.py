from policyengine_us.model_api import *


class mn_social_security_subtraction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota social security subtraction"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/2022/cite/290.0132#stat.290.0132.26",
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.26",
        "https://www.taxformfinder.org/forms/2021/2021-minnesota-form-m1m.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2024-01/m1m-22.pdf",
        # 2020 Schedule M1M instructions, line 39 worksheet, step 8: federal
        # Schedule 1 adjustments only, not Form 1040 line 10b.
        "https://www.revenue.state.mn.us/sites/default/files/2024-01/m1m_20.pdf#page=8",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mn.tax.income.subtractions.social_security
        filing_status = tax_unit("filing_status", period)
        agi = tax_unit("adjusted_gross_income", period)
        reduction_start = p.reduction.start[filing_status]
        reduction_applies = agi > reduction_start
        us_taxable_oasdi = add(tax_unit, period, ["taxable_social_security"])
        if p.reduction.applies:
            reduction_increment = p.reduction.increment[filing_status]
            reduction_rate = p.reduction.rate
            agi_excess = max_(0, agi - reduction_start)
            reduction_fraction = np.ceil(agi_excess / reduction_increment)
            reduction_rate = min_(reduction_rate * reduction_fraction, 1)
            reduction = reduction_rate * us_taxable_oasdi
            simplified_reduction = max_(us_taxable_oasdi - reduction, 0)
        else:
            simplified_reduction = 0
        # specify parameters
        filing_status = tax_unit("filing_status", period)

        total_benefit_fraction = p.total_benefit_fraction
        income_amount = p.income_amount[filing_status]
        alt_amount = p.alternative_amount[filing_status]
        # calculate subtraction amount (following "Worksheet for line 12")
        # ... US-taxable social security benefits
        # ... alternative benefit subtraction amount
        us_gross_income = add(tax_unit, period, ["irs_gross_income"])
        # Candidate: us-mn:social-security-alternate-taxable-benefits
        # Subdivision 26 uses modified AGI plus half of taxable section 86
        # benefits. Schedule M1M uses gross benefits on line 6a instead.
        taxable_railroad = add(
            tax_unit, period, ["taxable_railroad_social_security_equivalent_benefits"]
        )
        taxable_section_86 = us_taxable_oasdi + taxable_railroad
        adj_income = us_gross_income - taxable_section_86
        half_benefits = taxable_section_86 * total_benefit_fraction
        tax_exempt_int = add(tax_unit, period, ["tax_exempt_interest_income"])
        sum_income = adj_income + half_benefits + tax_exempt_int
        us_ald = tax_unit("above_the_line_deductions", period)
        student_loan_int = add(tax_unit, period, ["student_loan_interest"])
        # Step 8 counts the Schedule 1 adjustments, so not the 2020
        # charitable deduction for non-itemizers (Form 1040 line 10b).
        charitable_ald = tax_unit("charitable_contributions_ald", period)
        mn_ald = max_(0, us_ald - student_loan_int - charitable_ald)
        income = max_(0, sum_income - mn_ald)
        net_income = max_(0, income - income_amount)
        alt_sub_amt = max_(0, alt_amount - (net_income * p.net_income_fraction))
        # Minnesota subtracts the railroad amount separately.
        main_reduction = min_(us_taxable_oasdi, alt_sub_amt)
        if p.reduction.applies:
            return where(
                reduction_applies,
                max_(main_reduction, simplified_reduction),
                us_taxable_oasdi,
            )
        else:
            return max_(main_reduction, simplified_reduction)
