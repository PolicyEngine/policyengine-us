from policyengine_us.model_api import *


class wa_pte_nontaxable_railroad_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Railroad retirement income excluded from federal AGI for Washington property tax relief"
    unit = USD
    definition_period = YEAR
    reference = "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.383"
    defined_for = StateCode.WA

    def formula(tax_unit, period, parameters):
        # RCW 84.36.383(2) and (7)(g) add benefits omitted from AGI for the
        # claimant and spouse. Other cotenants' income is supplied separately.
        return tax_unit_non_dep_add(
            tax_unit,
            period,
            [
                "tax_exempt_railroad_social_security_equivalent_benefits",
                "tax_exempt_railroad_pension_benefits",
            ],
        )
