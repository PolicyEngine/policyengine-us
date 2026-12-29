from policyengine_us.model_api import *


class medicaid_family_medically_needy_expenses(Variable):
    value_type = float
    entity = Person
    label = "Allowable bills for the applicant's family Medicaid spenddown this month"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Enter the total verified bills applicable to this applicant in "
        "this budget month, including qualifying relatives' bills. Exclude "
        "third-party payments except qualifying state or local public funds. "
        "Florida can count paid and unpaid bills, including an unpaid balance "
        "not previously applied to a successful spenddown. "
        "Texas counts eligible unpaid bills, qualifying payments and eligible public agency payments in a potential eligibility month. "
        "Annual out-of-pocket totals do not establish eligibility or dates."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831#d",
        # PDF pages 41-46
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=41",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1530-medical-dental-benefits",
    )

    def formula(person, period, parameters):
        # A bill is a one-time expense. Prevent Core carrying an entered
        # amount forward to subsequent unspecified months.
        return 0
