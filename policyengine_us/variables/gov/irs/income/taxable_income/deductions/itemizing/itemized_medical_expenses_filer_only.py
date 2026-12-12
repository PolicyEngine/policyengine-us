from policyengine_us.model_api import *


class itemized_medical_expenses_filer_only(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Supplied medical subtotal excludes dependent-paid health premiums"
    definition_period = YEAR
    documentation = (
        "Set this when a supplied itemized_medical_expenses amount already "
        "excludes health insurance premiums paid by dependents. North Dakota "
        "adds those premiums to the renter refund's paid costs. New Jersey "
        "does not subtract dependents' deducted premiums a second time, and "
        "Montana's 2017–2023 joint deduction leaves them out when removing "
        "the premiums in the subtotal. The legacy default for these state "
        "adjustments treats the supplied subtotal as "
        "already reflecting dependent-paid health premiums. When this is true, "
        "any supplied applied exclusion covers the filers' premiums only."
    )
