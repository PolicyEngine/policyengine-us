from policyengine_us.model_api import *


class ne_income_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "NE income tax"
    unit = USD
    definition_period = YEAR
    reference = (
        # Neb. Rev. Stat. 77-2715(1) and 77-2715.07
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2715",
        "https://nebraskalegislature.gov/laws/statutes.php?statute=77-2715.07",
        # 2026 booklet, line 35 and the Federal Tax Liability Worksheet
        "https://revenue.nebraska.gov/sites/default/files/doc/tax-forms/2026/f_individual_income_tax_booklet.pdf#page=15",
    )
    defined_for = StateCode.NE
    adds = ["ne_income_tax_before_refundable_credits"]
    subtracts = ["ne_refundable_credits"]
