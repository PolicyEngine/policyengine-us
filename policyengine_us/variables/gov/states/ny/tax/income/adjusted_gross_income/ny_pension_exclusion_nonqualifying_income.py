from policyengine_us.model_api import *


class ny_pension_exclusion_nonqualifying_income(Variable):
    value_type = float
    entity = Person
    label = "New York nonqualifying pension and annuity income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
    documentation = (
        "Include annuities purchased with your own funds and unrelated to work, "
        "payments received as a nonemployee spouse under a court-issued qualified "
        "domestic relations order or a New York court's domestic relations order, "
        "employer nonelective and matching contributions you designated to a Roth "
        "account, and IRA, Keogh or 401(k) payments attributable to contributions "
        "made after retirement. "
        "Use the one-time entry for a lump sum from an employer plan such "
        "as a 401(k). Only periodic employer payments qualify. An otherwise "
        "qualifying IRA lump sum needs no adjustment. "
        "If you enter ny_pension_exclusion_beneficiary_share, include only "
        "your own nonqualifying pensions, annuities and account payments here. "
        "Limit the share to qualifying inherited payments instead. Without "
        "a share, include nonqualifying inherited payments here too. "
        "This amount carries forward like pension income. Enter 0 for a "
        "later year if the payments have ended. "
        "Enter only amounts included in your pension, annuity or retirement "
        "income for New York IT-201 line 29. Omit public pensions on line 26. "
        "Count each payment only once across all line 29 adjustments."
    )
    reference = (
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it201i-2025.htm#line-29"
    )


class ny_pension_exclusion_one_time_nonqualifying_income(Variable):
    value_type = float
    entity = Person
    label = "New York one-time nonqualifying pension and annuity income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    calculate_output = calculate_output_divide
    default_value = 0
    documentation = (
        "Include the receipt in its taxable income source. Enter here only "
        "the nonqualifying part that will not recur, such as an employer "
        "401(k) lump sum. An otherwise qualifying IRA lump sum needs no "
        "adjustment. Omit line 26 pensions. Count each dollar once across "
        "IT-201 line 29 adjustments. If you enter a beneficiary share, "
        "apply inherited restrictions there. This entry records timing only. "
        "Eligibility under Tax Law § 612(c)(3-a) and 20 NYCRR 112.3(c)(2) "
        "is unchanged. With $20,000 in taxable pensions each year, a $10,000 "
        "one-time payment in 2024 leaves $20,000 excluded in 2025. The same "
        "amount entered as continuing leaves $8,163.11 under the current "
        "projection. Enter zero when a continuing payment ends."
    )
    reference = (
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it201i-2025.htm#line-29"
    )
