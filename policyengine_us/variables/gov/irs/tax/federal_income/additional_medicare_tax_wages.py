from policyengine_us.model_api import *


class additional_medicare_tax_wages(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Medicare wages and tips for Additional Medicare Tax"
    unit = USD
    documentation = (
        "Total Medicare wages and tips from Form 8959, line 4. Defaults to "
        "modeled payroll wages for the filers. Supply line 4 when it includes "
        "tips from Form 4137 or wages from Form 8919 beyond the modeled wages."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s3101/#b-2",
        "https://www.irs.gov/pub/irs-prior/f8959--2025.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        return tax_unit_non_dep_sum("payroll_tax_gross_wages", tax_unit, period)
