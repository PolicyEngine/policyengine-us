from policyengine_us.model_api import *


class savers_credit_other_annuity_income(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    uprating = "calibration.gov.irs.soi.taxable_pension_income"
    default_value = 0
    label = "Annuity income from outside a qualified retirement plan"
    documentation = (
        "The part of the person's taxable private and public pension income "
        "that doesn't come from a qualified retirement plan, for example an "
        "annuity bought from an insurer. Form 8880 line 4 leaves it out, so "
        "it doesn't reduce the saver's credit."
    )
    reference = "https://www.irs.gov/pub/irs-pdf/f8880.pdf#page=2"
