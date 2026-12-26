from policyengine_us.model_api import *


class filer_meets_eitc_identification_requirements(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Filer meets EITC identification requirements"
    reference = (
        # IRC 32(c)(1)(E) specifies filer and spouse needs a taxpayer identification number.
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-E",
    )

    def formula(tax_unit, period, parameters):
        # Both head and spouse must meet the identification requirements:
        # a valid SSN, or any TIN where a state credit waives 32(m).
        person = tax_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        identification_accepted = person("eitc_identification_accepted", period)
        ineligible_head_or_spouse = is_head_or_spouse & ~identification_accepted
        return tax_unit.sum(ineligible_head_or_spouse) == 0
