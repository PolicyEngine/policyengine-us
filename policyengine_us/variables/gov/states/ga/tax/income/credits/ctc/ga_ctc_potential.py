from policyengine_us.model_api import *


class ga_ctc_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Georgia Child Tax Credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.GA
    reference = (
        # O.C.G.A. § 48-7-29.27, HB 136 (2025) Section 1-2
        "https://gov.georgia.gov/document/2025-signed-legislation/hb-136/download#page=3",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ga.tax.income.credits.ctc
        eligible_children = add(tax_unit, period, ["ga_ctc_eligible_child"])

        return eligible_children * p.amount
