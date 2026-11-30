from policyengine_us.model_api import *


class nc_wagering_losses_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "North Carolina wagering losses itemized deduction"
    unit = USD
    documentation = (
        "North Carolina itemized deduction, from 2025, for the wagering losses "
        "allowed under 26 U.S.C. 165(d), to the extent they are not deducted "
        "in arriving at adjusted gross income."
    )
    definition_period = YEAR
    reference = (
        # S.L. 2026-41, Section 44.2, PDF pages 607-608, adds G.S. 105-153.5(a)(2)e.
        "https://www.ncleg.gov/EnactedLegislation/SessionLaws/PDF/2025-2026/SL2026-41.pdf#page=607",
        # NCDOR Important Notice, New Itemized Deduction for Gambling Losses.
        "https://www.ncdor.gov/taxes-forms/information-tax-professionals/tax-bulletins-directives-and-other-important-notices/important-notices-and-frequently-asked-questions-personal-taxes/important-notice-impact-recently-enacted-laws-north-carolina-individual-and-corporate-income",
    )
    defined_for = StateCode.NC

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nc.tax.income.deductions.itemized
        # The federal deduction is the amount allowed under section 165(d).
        # PolicyEngine deducts no wagering losses in arriving at AGI.
        return p.wagering_losses.in_effect * tax_unit(
            "wagering_losses_deduction", period
        )
