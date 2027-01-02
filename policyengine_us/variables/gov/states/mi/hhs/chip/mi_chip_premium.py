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
    reference = (
        "https://www.michigan.gov/mdhhs/assistance-programs/healthcare/childrenteens/michild/qanda/michild-program-general-information",
        "https://www.ecfr.gov/current/title-42/section-457.535",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        child = person("age", period) < parameters(period).gov.hhs.chip.child.max_age
        exempt_child = child & person(
            "is_american_indian_or_alaska_native_for_chip", period
        )
        # Unborn-child coverage alone does not trigger the MIChild fee.
        perinatal = person("is_pregnant", period) & (
            ~child | ~person("is_chip_immigration_status_eligible", period)
        )
        has_chip_member = tax_unit.any(
            enrolled_in_chip(person, period) & ~exempt_child & ~perinatal
        )
        income_level = tax_unit("tax_unit_medicaid_income_level", period)
        p = parameters(period).gov.states.mi.hhs.chip
        return has_chip_member * p.premium.calc(income_level) * MONTHS_IN_YEAR
