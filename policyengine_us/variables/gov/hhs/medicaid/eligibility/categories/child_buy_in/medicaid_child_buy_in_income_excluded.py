from policyengine_us.model_api import *


class medicaid_child_buy_in_income_excluded(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Relative excluded from the child buy-in income budget"
    documentation = (
        "Report a family member on a separate full Medicaid case for Iowa. In "
        "Texas, report a relative receiving needs-based income or other Medicaid, "
        "including another MBIC recipient. Texas retains them in family size."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-6300-eligibility-income-budgeting",
    )

    def formula(person, period, parameters):
        return False
