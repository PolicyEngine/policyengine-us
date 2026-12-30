from policyengine_us.model_api import *


class ne_give_to_enable_contributions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Nebraska Give to Enable Support Program contributions"
    documentation = (
        "Contributions made during the year to the Give to Enable Support "
        "Program (the Give to Enable Support Cash Fund that the Nebraska State "
        "Treasurer administers). Enter only the part not deducted on the "
        "federal return, for example as a charitable contribution. The model "
        "does not check this input against charitable_cash_donations, which "
        "feeds the federal itemized charitable deduction and, from 2026, the "
        "non-itemizer charitable deduction, so enter each dollar of a gift in "
        "only one of the two."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2716",
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_individual_income_tax_booklet.pdf#page=24",
    )
    defined_for = StateCode.NE
