from policyengine_us.model_api import *


class taxable_public_pension_income(Variable):
    value_type = float
    entity = Person
    label = "taxable public pension income"
    unit = USD
    documentation = (
        "Taxable income from government employee pensions. Exclude military "
        "retirement pay and military survivor annuities. Enter them separately "
        "under military_retirement_pay and military_retirement_pay_survivors, "
        "respectively."
    )
    definition_period = YEAR
    uprating = "calibration.gov.irs.soi.taxable_pension_income"
