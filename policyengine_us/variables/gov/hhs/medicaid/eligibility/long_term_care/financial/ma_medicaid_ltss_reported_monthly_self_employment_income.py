from policyengine_us.model_api import *


class ma_medicaid_ltss_reported_monthly_self_employment_income(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts Medicaid LTSS reported monthly self-employment income"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional monthly net self-employment income (including SSTB) "
        "included inside explicitly reported monthly "
        "medicaid_ltss_reported_gross_earned_income for Massachusetts "
        "MassHealth institutional applicants. Under 26 U.S.C. § 3102 and "
        "130 CMR 520.014(A)(2), default employee FICA withholding applies "
        "only to employer wages and not self-employment income. When "
        "medicaid_ltss_reported_gross_earned_income is explicitly supplied "
        "and this variable is left at -1 (default), Massachusetts treats "
        "100% of that reported monthly earned amount as employee wages "
        "rather than inferring monthly self-employment income from annual "
        "averages. Month-scoped (resets to -1 in other months)."
    )
    reference = (
        "https://www.sec.state.ma.us/reg_pub/pdf/100/130520.pdf#page=19",
        "https://uscode.house.gov/us/usc/119-134/t26/s3102/",
    )

    def formula(person, period, parameters):
        return -1
