from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mn.tax.income.credits.cdcc.mn_cdcc import (
    mn_cdcc as baseline_mn_cdcc,
)


# Repealing Minnesota Bill HF1938 to pre 2023 rules
def create_mn_walz_hf1938_repeal() -> Reform:
    class mn_refundable_credits(Variable):
        value_type = float
        entity = TaxUnit
        label = "Minnesota refundable income tax credits"
        unit = USD
        definition_period = YEAR
        reference = (
            "https://www.revenue.state.mn.us/sites/default/files/2021-12/m1ref_21_0.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2022-12/m1ref_22.pdf",
        )
        defined_for = StateCode.MN

        def formula(tax_unit, period, parameters):
            if period.start.year >= 2023:
                instant_str = f"2022-01-01"
            else:
                instant_str = period
            p = parameters(instant_str).gov.states.mn.tax.income.credits
            return add(tax_unit, period, p.refundable)

    class mn_social_security_subtraction(Variable):
        value_type = float
        entity = TaxUnit
        label = "Minnesota social security subtraction"
        unit = USD
        definition_period = YEAR
        reference = (
            "https://www.taxformfinder.org/forms/2021/2021-minnesota-form-m1m.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2024-01/m1m-22.pdf",
        )
        defined_for = StateCode.MN

        def formula(tax_unit, period, parameters):
            # specify parameters
            filing_status = tax_unit("filing_status", period)
            p = parameters(period).gov.states.mn.tax.income.subtractions.social_security
            total_benefit_fraction = p.total_benefit_fraction
            income_amount = p.income_amount[filing_status]
            net_income_fraction = p.net_income_fraction
            alt_amount = p.alternative_amount[filing_status]
            # calculate subtraction amount (following "Worksheet for line 12")
            # ... US-taxable social security benefits
            us_taxable_oasdi = add(tax_unit, period, ["taxable_social_security"])
            # ... alternative benefit subtraction amount
            us_gross_income = add(tax_unit, period, ["irs_gross_income"])
            adj_income = us_gross_income - us_taxable_oasdi
            total_oasdi = add(tax_unit, period, ["social_security"])
            oasdi_amount = total_oasdi * total_benefit_fraction
            tax_exempt_int = add(tax_unit, period, ["tax_exempt_interest_income"])
            sum_income = adj_income + oasdi_amount + tax_exempt_int
            us_ald = tax_unit("above_the_line_deductions", period)
            student_loan_int = add(tax_unit, period, ["student_loan_interest_ald"])
            mn_ald = max_(0, us_ald - student_loan_int)
            income = max_(0, sum_income - mn_ald)
            net_income = max_(0, income - income_amount)
            alt_sub_amt = max_(0, alt_amount - (net_income * net_income_fraction))
            return min_(us_taxable_oasdi, alt_sub_amt)

    class mn_standard_deduction(Variable):
        value_type = float
        entity = TaxUnit
        label = "Minnesota standard deduction"
        unit = USD
        definition_period = YEAR
        reference = (
            "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_21.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2024-02/m1-inst-22.pdf",
        )
        defined_for = StateCode.MN

        # Through 2018 the baseline formula applies.
        def formula_2019(tax_unit, period, parameters):
            p = parameters(period).gov.states.mn.tax.income.deductions.standard
            # ... calculate pre-limitation amount
            filing_status = tax_unit("filing_status", period)
            base_amt = p.base[filing_status]
            aged_blind_count = tax_unit("aged_blind_count", period)
            extra_amt = aged_blind_count * p.extra[filing_status]
            unlimited_std_ded = base_amt + extra_amt
            # The repeal leaves Minn. Stat. 290.0123, subd. 3 in place: as in
            # the baseline, a filer whom another taxpayer can claim as a
            # dependent is limited to the greater of a minimum amount or
            # earned income plus an additional amount, up to the single base.
            dependent_elsewhere = tax_unit(
                "head_or_spouse_is_dependent_elsewhere", period
            )
            earned_income = tax_unit(
                "standard_deduction_worksheet_earned_income", period
            )
            dependent_limit = max_(
                p.dependent.amount,
                min_(
                    earned_income + p.dependent.additional_earned_income,
                    p.base.SINGLE,
                ),
            )
            std_ded = where(
                dependent_elsewhere,
                min_(unlimited_std_ded, dependent_limit),
                unlimited_std_ded,
            )
            # ... calculate standard deduction offset
            std_ded_offset = p.reduction.alternate.rate * std_ded
            agi = tax_unit("adjusted_gross_income", period)
            excess_agi = max_(0, agi - p.reduction.agi_threshold.low[filing_status])
            excess_agi_offset = p.reduction.excess_agi_fraction.low * excess_agi
            offset = min_(std_ded_offset, excess_agi_offset)
            return max_(0, std_ded - offset)

    class mn_itemized_deductions(Variable):
        value_type = float
        entity = TaxUnit
        label = "Minnesota itemized deductions"
        unit = USD
        definition_period = YEAR
        reference = (
            # Subdivisions 2(c)(1) and 5(3)
            "https://www.revisor.mn.gov/statutes/2022/cite/290.0122",
            "https://www.revisor.mn.gov/laws/2023/0/Session+Law/Chapter/64/#laws.1.18.0",
            "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_21_0.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_21.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_22.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2024-02/m1-inst-22.pdf",
        )
        defined_for = StateCode.MN

        # Through 2018 the baseline formula applies.
        def formula_2019(tax_unit, period, parameters):
            # 2021 Form M1 instructions say:
            #   You may claim the Minnesota standard deduction or itemize
            #   your deductions on your Minnesota return. You will generally
            #   pay less Minnesota income tax if you take the larger of your
            #   itemized or standard deduction.
            # ... calculate pre-limitation itemized deductions
            # Subd. 5(3) excludes federally deducted mortgage insurance.
            p = parameters(period).gov.states.mn.tax.income.deductions.itemized
            itm_deds_less_salt = tax_unit("itemized_deductions_less_salt", period)
            if p.disallowed_interest_components:
                itm_deds_less_salt = itm_deds_less_salt - add(
                    tax_unit, period, p.disallowed_interest_components
                )
            # The Legislature amended only subdivision 2 of section 290.0122
            # in House File 1938 (Laws 2023, chapter 64). Keep Minnesota's
            # property tax cap (subd. 3) and charitable amount (subd. 4)
            # under the repeal.
            property_taxes = tax_unit("mn_property_tax_deduction", period)
            charity_adjustment = tax_unit("mn_charitable_deduction", period) - tax_unit(
                "charitable_deduction", period
            )
            # Schedule M1SA line 19 takes Minnesota's own casualty and theft
            # loss (Schedule M1CAT) in place of the federal one.
            federal_casualty_loss = tax_unit("casualty_loss_deduction", period)
            mn_casualty_loss = tax_unit("mn_casualty_loss_deduction", period)
            # Subd. 6 (Minnesota's 10% medical floor) also stands under the
            # repeal, as in the baseline.
            federal_medical = tax_unit("medical_expense_deduction", period)
            mn_medical = tax_unit("mn_medical_expense_deduction", period)
            # Subd. 9 (no educator expenses) also stands under the repeal, as
            # in the baseline.
            federal_educator_expenses = tax_unit(
                "itemized_educator_expense_deduction", period
            )
            # Subd. 7 (employee expenses) also stands under the repeal.
            federal_misc = tax_unit("misc_deduction", period)
            mn_misc = tax_unit("mn_misc_deduction", period)
            mn_itm_deds = (
                itm_deds_less_salt
                - federal_misc
                + mn_misc
                - federal_casualty_loss
                + mn_casualty_loss
                - federal_medical
                + mn_medical
                - federal_educator_expenses
                + property_taxes
                + charity_adjustment
            )
            # ... calculate itemized deductions offset
            # Subd. 2(c)(1) (2022), now (d)(1), exempts investment interest.
            # As in the baseline: Minn. Stat. 290.0122, subd. 2(d)(3) leaves
            # the subd. 8 losses, including wagering losses, out of the
            # limitation.
            exempt_deds = add(
                tax_unit,
                period,
                [
                    "mn_medical_expense_deduction",
                    "investment_interest_expense",
                    "mn_casualty_loss_deduction",
                    "wagering_losses_deduction",
                ],
            )
            net_deds = max_(0, mn_itm_deds - exempt_deds)
            net_deds_offset = p.reduction.alternate.rate * net_deds
            agi = tax_unit("adjusted_gross_income", period)
            filing_status = tax_unit("filing_status", period)
            excess_agi = max_(0, agi - p.reduction.agi_threshold.low[filing_status])
            excess_agi_offset = p.reduction.excess_agi_fraction.low * excess_agi
            offset = min_(net_deds_offset, excess_agi_offset)
            return max_(0, mn_itm_deds - offset)

    class mn_cdcc(Variable):
        value_type = float
        entity = TaxUnit
        label = "Minnesota child and dependent care expense credit"
        unit = USD
        definition_period = YEAR
        reference = (
            "https://www.revenue.state.mn.us/sites/default/files/2023-02/m1cd_21.pdf",
            "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1cd_22_0.pdf",
        )
        defined_for = StateCode.MN

        def formula(tax_unit, period, parameters):
            if period.start.year <= 2020:
                return where(
                    tax_unit("mn_cdcc_eligible", period),
                    baseline_mn_cdcc.formula(tax_unit, period, parameters),
                    0,
                )
            p = parameters(period).gov.states.mn.tax.income.credits.cdcc
            # The pre-2023 credit was the IRC 21 credit (Minn. Stat. 290.067,
            # subd. 1(a)), as in the baseline: IRC 21(e)(2) and (4) for
            # separate filers, IRC 21(b)(1) qualifying individuals, and the
            # IRC 21(c) reduction for excluded dependent care benefits.
            eligible = tax_unit("cdcc_filing_status_eligible", period)
            dep_count = tax_unit("count_cdcc_eligible", period)
            excluded_benefits = tax_unit("dependent_care_assistance_exclusion", period)
            expense = max_(
                tax_unit("cdcc_qualified_care_expenses", period) - excluded_benefits,
                0,
            )
            # ... cap expense by number of qualifying dependents
            eligible_count = min_(dep_count, p.maximum_dependents)
            expense = min_(
                expense,
                max_(p.maximum_expense * eligible_count - excluded_benefits, 0),
            )
            # ... cap expense by lower earnings of head and spouse if present
            expense = min_(expense, tax_unit("cdcc_credit_earned_income_limit", period))
            # calculate pre-phaseout credit amount
            agi = tax_unit("adjusted_gross_income", period)
            pre_po_amount = expense * p.expense_fraction.calc(agi)
            # calculate post-phaseout credit amount
            excess_agi = max_(0, agi - p.phaseout_threshold)
            po_amount = excess_agi * p.phaseout_rate
            amount = max_(0, pre_po_amount - po_amount)
            # credit amount only for eligibles
            return eligible * amount

    class reform(Reform):
        def apply(self):
            self.neutralize_variable("mn_public_pension_subtraction")
            self.update_variable(mn_social_security_subtraction)
            self.update_variable(mn_refundable_credits)
            self.update_variable(mn_standard_deduction)
            self.update_variable(mn_itemized_deductions)
            self.update_variable(mn_cdcc)

    return reform


def create_mn_walz_hf1938_repeal_reform(parameters, period, bypass: bool = False):
    if bypass or reform_is_active(
        parameters, period, "gov.contrib.states.mn.walz.hf1938.repeal"
    ):
        return create_mn_walz_hf1938_repeal()
    return None


mn_walz_hf1938 = create_mn_walz_hf1938_repeal_reform(None, None, bypass=True)
