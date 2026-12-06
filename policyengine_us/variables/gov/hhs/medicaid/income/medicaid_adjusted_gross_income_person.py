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
        "Use annual taxable receipts when timing is unknown. "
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
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)",
    )

    def formula(person, period, parameters):
        gross_income = person("medicaid_irs_gross_income", period)
        sources = parameters(period).gov.irs.gross_income.sources
        if "taxable_ak_energy_relief" in sources:
            relief = max_(0, person("taxable_ak_energy_relief", period))
            timing = person("medicaid_ak_pfd_payment_timing", period)
            known_timing = timing != timing.possible_values.UNKNOWN
            in_receipt_month = timing == timing.possible_values.INCOME_MONTH
            dividend = dividend_received = 0
            if "ak_permanent_fund_dividend" in sources:
                dividend = max_(0, person("ak_permanent_fund_dividend", period))
                reported = person("medicaid_ak_pfd_dividend_received", period)
                dor = parameters(period).gov.states.ak.dor
                # Only the regular portion of the scheduled combined payment
                # belongs in its receipt month by default.
                combined_dividend = where(
                    dor.combined_pfd_payment_month > 0,
                    min_(dividend, dor.permanent_fund_dividend),
                    dividend,
                )
                dividend_received = where(
                    reported >= 0,
                    min_(reported, dividend),
                    where(in_receipt_month, combined_dividend, 0),
                )
            # Replace annual receipts with annualized receipts in the assessed
            # month. The filing check continues to use the annual amounts.
            monthly_receipts = dividend_received + where(in_receipt_month, relief, 0)
            gross_income = gross_income + where(
                (relief > 0) & known_timing,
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
