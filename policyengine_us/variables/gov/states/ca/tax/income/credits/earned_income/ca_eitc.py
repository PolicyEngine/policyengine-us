from policyengine_us.model_api import *


class ca_eitc(Variable):
    value_type = float
    entity = TaxUnit
    label = "CalEITC"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=RTC&sectionNum=17052",  # (b) and (o)
        "https://www.ftb.ca.gov/forms/2022/2022-3514-instructions.html",
        "https://www.ftb.ca.gov/forms/2023/2023-3514-instructions.html",  # California Earned Income Tax Credit Worksheet
        "https://www.ftb.ca.gov/forms/2024/2024-3514-booklet.html",
        "https://www.ftb.ca.gov/forms/2025/2025-3514-booklet.html",
        "https://www.ftb.ca.gov/forms/2026/2026-3514-booklet.html",
    )
    defined_for = "ca_eitc_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ca.tax.income.credits.earned_income
        final = p.phase_out.final
        child_count = tax_unit("ca_eitc_child_count", period)
        adjustment_factor = p.adjustment.factor
        # R&TC 17052(o)(1) scales its dollar amounts of credit with the year's
        # adjustment factor.
        scale = adjustment_factor / final.base_adjustment_factor

        # First schedule, R&TC 17052(b).
        phase_in_rate = p.phase_in.rate.calc(child_count)
        phase_in_end = p.earned_income_amount.calc(child_count)
        phase_out_rate = p.phase_out.rate.calc(child_count)
        phase_out_start = p.phase_out.start.calc(child_count)

        # Final schedule, R&TC 17052(o): it replaces the first once the first
        # schedule's credit has fallen to the starting credit and income has
        # reached the final schedule's own earned income amount.
        final_starting_credit = final.start.calc(child_count) * scale
        final_start = final.earned_income_amount.calc(child_count)
        final_max = final.credit_percentage.calc(child_count) * final_start
        final_rate = final.rate.calc(child_count)
        final_min = final.min_amount * scale

        def first_schedule(income):
            phased_in = phase_in_rate * min_(income, phase_in_end)
            phased_out = phase_out_rate * max_(0, income - phase_out_start)
            return adjustment_factor * max_(0, phased_in - phased_out)

        def final_schedule(income):
            return adjustment_factor * (final_max - final_rate * (income - final_start))

        def credit_for(income):
            first_credit = first_schedule(income)
            uses_final = (first_credit <= final_starting_credit) & (
                income >= final_start
            )
            final_credit = final_schedule(income)
            width = final.table_band_width
            if width and adjustment_factor == final.base_adjustment_factor:
                # FTB 3514 bands include both endpoints, e.g. $19,951 to
                # $20,000. Keep the formula where the midpoint is still
                # on the first schedule or the lookup includes cents.
                upper = np.ceil(income.astype(np.float64) / width) * width
                midpoint = upper - (width - 1) / 2
                use_table = (
                    uses_final
                    & (income == round_(income))
                    & (midpoint >= final_start)
                    & (first_schedule(midpoint) <= final_starting_credit)
                )
                final_credit = where(
                    use_table, round_(final_schedule(midpoint)), final_credit
                )
            credit = where(uses_final, max_(final_credit, final_min), first_credit)
            # FTB 3514: earned income and federal AGI must both be below the limit.
            return where(income < final.end, credit, 0)

        earned_income = tax_unit("ca_eitc_earned_income", period)
        agi = tax_unit("adjusted_gross_income", period)
        # The California Earned Income Tax Credit Worksheet (FTB 3514
        # instructions) figures the credit on California earned income (line 2)
        # and on federal AGI (line 5) and takes the smaller (line 6) -- the same
        # earned-income/AGI comparison the federal EITC uses. Per RTC 17052(a)
        # / IRC 32(a)(2)(B), the AGI branch uses "adjusted gross income (or, if
        # greater, the earned income)", so the AGI lookup runs on the greater of
        # federal AGI and earned income (mirroring federal eitc_reduction). When
        # AGI <= earnings this makes the min_ a no-op (worksheet line 5 blank).
        higher_income = max_(earned_income, agi)
        return min_(credit_for(earned_income), credit_for(higher_income))
