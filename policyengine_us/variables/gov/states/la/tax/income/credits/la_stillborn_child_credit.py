from policyengine_us.model_api import *


class la_stillborn_child_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana refundable stillborn child credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.LA
    documentation = (
        "For Louisiana, tax_unit_stillborn_children counts only stillbirths "
        "that meet La. R.S. 47:297.19(B): a spontaneous (not induced) loss "
        "that requires a certified fetal death certificate and occurs after "
        "at least 20 complete weeks of gestation or at a weight of at least "
        "350 grams. Report the count only on the return filed by the "
        "taxpayer named as the mother on that certificate, for the tax year "
        "of the stillbirth. The credit is a flat amount per return."
    )
    reference = (
        "https://www.legis.la.gov/legis/Law.aspx?d=1240474",
        "https://dam.ldr.la.gov/taxforms/IT540i-WEB-2025-Revised-7-26.pdf#page=11",
    )

    def formula_2022(tax_unit, period, parameters):
        amount = parameters(period).gov.states.la.tax.income.credits.stillborn
        stillbirths = tax_unit("tax_unit_stillborn_children", period)
        # La. R.S. 47:297.19(C) and Schedule F code 76F set one amount per
        # return, not per stillbirth.
        return amount * (stillbirths > 0)
