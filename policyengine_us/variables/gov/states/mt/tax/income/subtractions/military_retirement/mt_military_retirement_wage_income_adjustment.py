from policyengine_us.model_api import *


class mt_military_retirement_wage_income_adjustment(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Adjustment to Montana source wage income for the military retirement exemption"
    )
    unit = USD
    definition_period = YEAR
    documentation = (
        "The amount to add to the head's and spouse's wages, Schedule C, "
        "nonpassive partnership and S corporation, and Schedule F income, "
        "each at least zero, to reach the return's Montana source wage "
        "income. Enter a negative amount for work done outside Montana or a "
        "passive business or farm. For part-year residents, Form WMRE lines "
        "2 to 5 count only resident earnings. Also subtract pre-move earnings, "
        "including work in Montana, without subtracting any earnings twice. "
        "Enter a positive amount for a Montana "
        "rental business that is not passive, or to undo a loss from outside "
        "Montana. An entry applies only to its own tax year."
    )
    reference = (
        "https://archive.legmt.gov/bills/mca/title_0150/chapter_0300/part_0210/section_0200/0150-0300-0210-0200.html",  # (8)(b)
        "https://rules.mt.gov/api/policy-library-public/collections/aec52c46-128e-4279-9068-8af5d5432d74/policies/3e7310ba-441e-4b10-ac7a-48770622f709/document/87309b9d-15b9-4c4a-b962-91c8ebd32ad3",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        # The formula keeps an entry from carrying forward to a later year.
        return tax_unit.filled_array(0)
