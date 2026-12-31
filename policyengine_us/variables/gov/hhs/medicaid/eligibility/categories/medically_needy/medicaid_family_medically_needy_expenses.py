from policyengine_us.model_api import *


class medicaid_family_medically_needy_expenses(Variable):
    value_type = float
    entity = Person
    label = "Allowable bills for the applicant's family Medicaid spenddown this month"
    unit = USD
    definition_period = MONTH
    documentation = (
        "The tax unit's yearly medical costs, spread evenly over the months, "
        "as in the budget for aged and disabled people. When dates are known, "
        "enter the total verified bills applicable to this applicant in "
        "each budget month, including qualifying relatives' bills. Exclude "
        "third-party payments except qualifying state or local public funds. "
        "Florida can count paid and unpaid bills, including an unpaid balance "
        "not previously applied to a successful spenddown. "
        "Texas counts eligible unpaid bills, qualifying payments and eligible public agency payments in a potential eligibility month. "
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831#d",
        # PDF pages 41-46
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=41",
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1530-medical-dental-benefits",
    )

    def formula(person, period, parameters):
        # The formula also stops Core from carrying an entered bill forward.
        return person.tax_unit.sum(
            person("medicaid_medically_needy_medical_expenses", period)
        )
