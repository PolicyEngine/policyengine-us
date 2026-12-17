from policyengine_us.model_api import *


class la_stillborn_child_credit_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Louisiana stillborn child credit eligibility"
    definition_period = YEAR
    documentation = """
    Whether this Louisiana return includes the taxpayer who experienced a
    qualifying stillbirth in the tax year and is named as the mother on the
    certified fetal death certificate. The loss must be spontaneous (not
    induced), require the certificate, and meet either the 20 complete weeks
    of gestation or 350 grams threshold.
    """
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=1240474",
        "https://dam.ldr.la.gov/taxforms/IT540i-WEB-2025-Revised-7-26.pdf#page=11",
    )
