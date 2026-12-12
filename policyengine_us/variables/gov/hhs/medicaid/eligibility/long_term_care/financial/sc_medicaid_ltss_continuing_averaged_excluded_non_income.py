from policyengine_us.model_api import *


class sc_medicaid_ltss_continuing_averaged_excluded_non_income(Variable):
    value_type = float
    entity = Person
    label = "South Carolina continuing averaged monthly federal excluded non-income"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly averaged federal excluded non-income (e.g., VA UME, $90 "
        "reduced VA pension, Nazi persecution restitution) included within "
        "sc_medicaid_ltss_continuing_averaged_monthly_income for a continuing "
        "South Carolina beneficiary with variable income under S.C. Code "
        "Regs. 126-365(H)(3)-(4). When "
        "sc_medicaid_ltss_continuing_averaged_monthly_income is supplied (>= 0) "
        "in a continuing month, only this averaged exclusion (not raw "
        "current-month medicaid_ltss_excluded_non_income) is deducted."
    )
    reference = (
        "https://www.scstatehouse.gov/query?conid=7768413&key=98732&op=codeofregssearch&perpage=10&searchtext=Regulations&start=30",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month averaged exclusion from carrying into later months.
        return 0
