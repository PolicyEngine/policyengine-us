from policyengine_us.model_api import *


class id_health_insurance_premiums_medical_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Claimant medical deduction for Idaho health premium subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.ID
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title63/T63CH30/SECT63-3022P/",
        # PDF pages 48-49 (Form 39R, line 18 and worksheet lines 1-8).
        "https://tax.idaho.gov/wp-content/uploads/forms/EIN00046/EIN00046_03-02-2026.pdf#page=48",
        "https://www.irs.gov/pub/irs-prior/i1040sca--2025.pdf#page=2",
        # CPS ASEC wording of the premium and medical care questions, PDF
        # pages 2-3.
        "https://www.census.gov/content/dam/Census/library/working-papers/2015/demo/Medical-Out-of-pocket-Expenses-CPSASEC-2013-2014.pdf#page=2",
    )
    documentation = (
        "The federal Schedule A medical expense deduction for this tax unit "
        "and year, used on line 6 of Idaho's Form 39R worksheet. Other medical "
        "expenses are recorded on the person cared for. The federal estimate "
        "treats those costs as filer-paid except for the portion in "
        "tax_unit_dependent_paid_other_medical_expenses. To use actual Schedule A "
        "figures, supply the line 4 deduction as medical_expense_deduction or "
        "the line 1 subtotal as itemized_medical_expenses."
    )

    def formula(tax_unit, period, parameters):
        return max_(0, tax_unit("medical_expense_deduction", period))
