from policyengine_us.model_api import *


class tx_mbi_verified_tax_credits(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid Buy-In applicant's documented annual earned income tax credit refund and child tax credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.TX
    # M-6110 and M-6120 use annual amounts verified for the applicant.
    # A simulated current tax unit credit may belong to another person.
    reference = "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/m-6100-income-eligibility-budget"
