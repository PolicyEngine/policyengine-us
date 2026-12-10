from policyengine_us.model_api import *


class medicaid_adjusted_gross_income_person(Variable):
    value_type = float
    entity = Person
    label = "Federal adjusted gross income for Medicaid MAGI household rules"
    unit = USD
    documentation = (
        "Each person's AGI for Medicaid MAGI-based income: their own gross "
        "income less their own above-the-line deductions "
        "(above_the_line_deductions_person). On a joint return a deduction "
        "that belongs to one spouse, such as their IRA deduction, lowers only "
        "that spouse's amount. A business loss is divided between the spouses "
        "as loss_ald_person divides it (see that variable), so it can lower "
        "both spouses' amounts. Medicaid counts a lump-sum Alaska dividend "
        "paid with taxable energy relief only in the receipt month when "
        "timing is known or estimated from the distribution schedule. "
        "Actual regular dividend and taxable relief amounts received in the "
        "assessed month take precedence over the timing estimates. "
        "Use annual taxable receipts when timing is unknown and the actual "
        "amounts received in the assessed month are not both reported. "
        "A tax unit dependent's amount is "
        "their own income less their own person-level deductions, alimony "
        "paid included; the dependent's own business and capital losses are "
        "not modeled. It can be negative; "
        "medicaid_household_income floors the household's total, not each "
        "person's amount."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partI-sec62.htm",
        # PDF pages 2-3 (§ 435.603(e)(1) and (h)(1))
        "https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol4/pdf/CFR-2025-title42-vol4-sec435-603.pdf#page=2",
    )

    def formula(person, period, parameters):
        gross_income = person("medicaid_irs_gross_income", period)
        sources = parameters(period).gov.irs.gross_income.sources
        if "taxable_ak_energy_relief" in sources:
            relief = max_(0, person("taxable_ak_energy_relief", period))
            timing = person("medicaid_ak_pfd_payment_timing", period)
            known_timing = timing != timing.possible_values.UNKNOWN
            in_receipt_month = timing == timing.possible_values.INCOME_MONTH
            reported_relief = person("medicaid_ak_pfd_energy_relief_received", period)
            relief_received = where(
                reported_relief >= 0,
                min_(reported_relief, relief),
                where(in_receipt_month, relief, 0),
            )
            reported_dividend = 0
            dividend = dividend_received = 0
            if "ak_permanent_fund_dividend" in sources:
                dividend = max_(0, person("ak_permanent_fund_dividend", period))
                reported_dividend = person("medicaid_ak_pfd_dividend_received", period)
                dor = parameters(period).gov.states.ak.dor
                income_month = person("medicaid_ak_pfd_income_month", period)
                known_income_month = (income_month >= 1) & (
                    income_month <= MONTHS_IN_YEAR
                )
                # Use the scheduled regular portion by default for the
                # scheduled month (or if no assessment month is supplied).
                # For a known receipt outside the schedule, the annual regular
                # amount is the default instead.
                use_scheduled_amount = (dor.combined_pfd_payment_month > 0) & (
                    (~known_income_month)
                    | (income_month == dor.combined_pfd_payment_month)
                )
                combined_dividend = where(
                    use_scheduled_amount,
                    min_(dividend, dor.permanent_fund_dividend),
                    dividend,
                )
                dividend_received = where(
                    reported_dividend >= 0,
                    min_(reported_dividend, dividend),
                    where(in_receipt_month, combined_dividend, 0),
                )
            # Replace annual receipts with annualized receipts in the assessed
            # month. The filing check continues to use the annual amounts.
            known_receipts = (reported_dividend >= 0) & (reported_relief >= 0)
            monthly_receipts = dividend_received + relief_received
            gross_income = gross_income + where(
                (relief > 0) & (known_timing | known_receipts),
                monthly_receipts * MONTHS_IN_YEAR - dividend - relief,
                0,
            )

        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - deductions

        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            basic_income = person.tax_unit("basic_income", period)
            # Divided equally between the head and spouse, as in
            # adjusted_gross_income_person.
            agi += basic_income * filer_share(person, period, 0 * basic_income)

        return agi
