from policyengine_us.model_api import *


class de_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Delaware Healthy Children Program annual premium"
    unit = USD
    documentation = (
        "Annual Delaware Healthy Children Program (separate CHIP) premium "
        "paid by the tax unit. Delaware waived premiums during the COVID-19 "
        "public health emergency and its unwinding period. DSSM 18700 "
        "permanently removed the premium effective January 1, 2024."
    )
    definition_period = YEAR
    defined_for = StateCode.DE
    reference = (
        "https://www.medicaid.gov/CHIP/Downloads/DE/DE-20-0003_0.pdf#page=2",
        "https://www.medicaid.gov/CHIP/Downloads/DE-23-0001-DRAL.pdf#page=1",
        "https://www.medicaid.gov/CHIP/Downloads/DE-24-0003-DE-24-0003-CHIP.pdf#page=2",
        "https://archive.regulations.delaware.gov/register/july2024/final/28%20DE%20Reg%2045%2007-01-24.htm",
    )

    def formula(tax_unit, period, parameters):
        has_chip_member = add(tax_unit, period, ["is_chip_eligible"]) > 0
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.de.hhs.chip
        return has_chip_member * p.premium.calc(income_level) * MONTHS_IN_YEAR
