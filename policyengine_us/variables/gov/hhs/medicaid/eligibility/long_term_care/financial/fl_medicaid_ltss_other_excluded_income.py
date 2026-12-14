from policyengine_us.model_api import *


class fl_medicaid_ltss_other_excluded_income(Variable):
    value_type = float
    entity = Person
    label = "Florida Medicaid LTSS other statutory excluded income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly earned or unearned income included in reported gross income "
        "that is excluded from Florida Institutional Care Program eligibility "
        "under Fla. Admin. Code Ann. R. 65A-1.713(2) and DCF ESS Manual "
        "§§1840.0103 and 1840.1000-1840.1006 other than exempt interest and "
        "dividends (for example, qualifying infrequent or irregular earned "
        "income up to $30/quarter or unearned income up to $60/quarter, and "
        "qualifying VA Aid and Attendance, Housebound, or Unreimbursed "
        "Medical Expense payments). This is a subset of gross income, not "
        "additional income."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=13",
        "https://ffic.myflfamilies.com/manual/1830.pdf#page=35",
    )
