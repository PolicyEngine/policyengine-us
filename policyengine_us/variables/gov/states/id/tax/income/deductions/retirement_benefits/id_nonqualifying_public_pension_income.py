from policyengine_us.model_api import *


class id_nonqualifying_public_pension_income(Variable):
    value_type = float
    entity = Person
    label = "Public pension income that doesn't qualify for the Idaho retirement benefits deduction"
    documentation = """
    The part of the person's taxable public pension income for the year that
    Idaho's retirement benefits deduction doesn't cover. Zero, the default,
    means the whole taxable public pension qualifies.

    Ordinary Federal Employees Retirement System (FERS) benefits belong here:
    under Rule 130.01.a they "generally do not qualify for the deduction".
    The qualifying Civil Service Retirement System (CSRS) part does not
    belong here: a FERS annuity received "by a retiree previously covered
    under the Civil Service Retirement System" qualifies "to the extent the
    retiree establishes the portion of the annuity attributable to coverage
    under the Civil Service Retirement System". Benefits from the base plan of
    the Public Employee Retirement System of Idaho also belong here.

    Enter the taxable amount only. The deduction already leaves out
    tax_exempt_public_pension_income. This input doesn't reduce military
    retirement benefits, and a negative amount counts as zero.
    """
    unit = USD
    definition_period = YEAR
    # The rate that moves taxable_public_pension_income, which holds this
    # amount, so an entry carried into a later year stays the same share of it.
    uprating = "calibration.gov.irs.soi.taxable_pension_income_per_capita"
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/title63/t63ch30/sect63-3022a/",
        # Rule 130.01.
        "https://files.dfm.idaho.gov/dfm-admin-website/rules/current/35/350101.pdf#page=22",
        # PDF pages 45-46
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=45",
    )
