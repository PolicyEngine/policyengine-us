from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.chip.chip_enrolled import enrolled_in_chip


class mi_chip_premium(Variable):
    value_type = float
    entity = TaxUnit
    label = "Michigan MIChild annual premium"
    unit = USD
    documentation = (
        "Annual Michigan MIChild (separate CHIP) premium paid by the tax "
        "unit. One flat monthly premium per family covers all CHIP-eligible "
        "children."
    )
    definition_period = YEAR
    defined_for = StateCode.MI
    reference = "https://www.michigan.gov/mdhhs/assistance-programs/healthcare/childrenteens/michild/qanda/michild-program-general-information"

    def formula(tax_unit, period, parameters):
        has_chip_member = tax_unit.any(enrolled_in_chip(tax_unit.members, period))
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.mi.hhs.chip
        return has_chip_member * p.premium.calc(income_level) * MONTHS_IN_YEAR
