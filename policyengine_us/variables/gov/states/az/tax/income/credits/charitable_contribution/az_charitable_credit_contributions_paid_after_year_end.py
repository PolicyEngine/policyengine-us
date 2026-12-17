from policyengine_us.model_api import *


class az_charitable_credit_contributions_paid_after_year_end(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Arizona charitable contributions paid after year end and used for the credit"
    )
    documentation = (
        "Enter the amount of qualifying charitable and foster care payments made "
        "after the end of the return year and elected onto that year's Arizona "
        "return under A.R.S. 43-1088(E). Include only the dollars used for the "
        "credit after the credit limits. Include these payments in the existing "
        "Arizona credit inputs for the return year and in gross charitable "
        "donations for the year they were paid."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = "https://www.azleg.gov/ars/43/01088.htm"

    def formula(tax_unit, period, parameters):
        # A return-year election applies only to the year it was reported for.
        return 0
