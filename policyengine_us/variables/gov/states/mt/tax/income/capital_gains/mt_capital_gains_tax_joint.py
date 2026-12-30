from policyengine_us.model_api import *


class mt_capital_gains_tax_joint(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana net long-term capital gains tax when married couples file jointly"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2023_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=6",
        # MCA 15-30-2103(2) and 15-30-3704 (Entrepreneur Magnet Act).
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0030/0150-0300-0210-0030.html",
        "https://mca.legmt.gov/bills/mca/title_0150/chapter_0300/part_0370/section_0040/0150-0300-0370-0040.html",
        "https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2026_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=2",
        # PDF pages 17, 20
        "https://revenue.mt.gov/files/forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2026_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=17",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.main.capital_gains
        # the tax for capital gains comes into effect after 2024
        if p.in_effect:
            # Line instructions from the 2024 Montana Individual Income Tax Return Form 2
            # https://revenue.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2/2024_Montana_Individual_Income_Tax_Return_Form_2.pdf#page=2
            # Line 1 — aggregate across persons for joint filing
            taxable_income = add(tax_unit, period, ["mt_taxable_income_joint"])
            # Line 2 — net long-term capital gain on the filers' return.
            capital_gains = tax_unit("mt_net_long_term_capital_gain", period)
            # Line 3
            lesser_of_cg_and_taxable_income = min_(capital_gains, taxable_income)
            # Lines 4-5 (from 2026): Entrepreneur Magnet Act gains are taxed
            # at 0% under MCA 15-30-3704. They stay out of ordinary income
            # (line 6 = line 1 - line 3), and they do not use up the 3% band,
            # since line 9 takes the lesser of line 5 and line 8.
            if p.entrepreneur_magnet_act.in_effect:
                magnet_gains = tax_unit(
                    "mt_entrepreneur_magnet_act_capital_gains", period
                )
                taxed_gains = max_(lesser_of_cg_and_taxable_income - magnet_gains, 0)
            else:
                taxed_gains = lesser_of_cg_and_taxable_income
            filing_status = tax_unit("filing_status", period)
            # Line 8 (line 6 before 2026)
            applicable_threshold = tax_unit(
                "mt_capital_gains_tax_applicable_threshold_joint", period
            )
            status = filing_status.possible_values

            lower_rate = select(
                [
                    filing_status == status.SINGLE,
                    filing_status == status.SEPARATE,
                    filing_status == status.JOINT,
                    filing_status == status.SURVIVING_SPOUSE,
                    filing_status == status.HEAD_OF_HOUSEHOLD,
                ],
                [
                    p.rates.single.amounts[0],
                    p.rates.separate.amounts[0],
                    p.rates.joint.amounts[0],
                    p.rates.surviving_spouse.amounts[0],
                    p.rates.head_of_household.amounts[0],
                ],
            )
            higher_rate = select(
                [
                    filing_status == status.SINGLE,
                    filing_status == status.SEPARATE,
                    filing_status == status.JOINT,
                    filing_status == status.SURVIVING_SPOUSE,
                    filing_status == status.HEAD_OF_HOUSEHOLD,
                ],
                [
                    p.rates.single.amounts[-1],
                    p.rates.separate.amounts[-1],
                    p.rates.joint.amounts[-1],
                    p.rates.surviving_spouse.amounts[-1],
                    p.rates.head_of_household.amounts[-1],
                ],
            )
            # Line 9 (line 7 before 2026)
            capital_gains_below_threshold = min_(applicable_threshold, taxed_gains)
            # Line 10
            lower_capital_gains_tax = capital_gains_below_threshold * lower_rate
            # Line 11
            income_above_threshold = max_(taxed_gains - applicable_threshold, 0)
            # Line 12
            higher_capital_gains_tax = income_above_threshold * higher_rate
            # Line 13
            return max_(lower_capital_gains_tax + higher_capital_gains_tax, 0)
            # Only apply tax if capital gains are positive

        return 0
