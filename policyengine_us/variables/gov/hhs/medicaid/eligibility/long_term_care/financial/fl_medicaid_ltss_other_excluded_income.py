from policyengine_us.model_api import *


class fl_medicaid_ltss_other_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Florida Medicaid LTSS other statutory excluded unearned income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly unearned income included in reported gross unearned income "
        "that is excluded from Florida Institutional Care Program eligibility "
        "under Fla. Admin. Code Ann. R. 65A-1.713(2) and DCF ESS Manual "
        "§§1840.1000-1840.1006 other than exempt interest and dividends "
        "(for example, qualifying infrequent or irregular income up to the "
        "quarterly $30/$60 limits and qualifying VA Aid and Attendance, "
        "Housebound, or Unreimbursed Medical Expense payments). This is a "
        "subset of gross unearned income, not additional income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
    )
