from policyengine_us.model_api import *


class ny_pension_exclusion_nonqualifying_income(Variable):
    value_type = float
    entity = Person
    label = "New York nonqualifying pension and annuity income"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NY
    uprating = "calibration.gov.irs.soi.taxable_pension_income"
    documentation = (
        "Include annuities purchased with your own funds and unrelated to work, "
        "payments received as a nonemployee spouse under a court-issued qualified "
        "domestic relations order or a New York court's domestic relations order, "
        "employer nonelective and matching contributions you designated to a Roth "
        "account, and IRA, Keogh or 401(k) payments attributable to contributions "
        "made after retirement. "
        "Include lump sums from employer plans such as a 401(k), since only "
        "periodic payments qualify. An otherwise qualifying IRA lump sum "
        "stays out. "
        "If you enter ny_pension_exclusion_beneficiary_share, include only "
        "your own nonqualifying pensions, annuities and account payments here. "
        "Limit the share to qualifying inherited payments instead. Without "
        "a share, include nonqualifying inherited payments here too. "
        "This amount carries forward like pension income. Enter 0 for a "
        "later year if the payments have ended. "
        "Enter only amounts included in your pension, annuity or retirement "
        "income for New York IT-201 line 29. Omit public pensions on line 26. "
        "Report each amount in only one of the two line 29 adjustments."
    )
    reference = (
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it201i-2025.htm#line-29"
    )
