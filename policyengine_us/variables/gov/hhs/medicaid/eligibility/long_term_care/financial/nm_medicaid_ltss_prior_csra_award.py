from policyengine_us.model_api import *


class nm_medicaid_ltss_prior_csra_award(Variable):
    value_type = float
    entity = Person
    label = "New Mexico prior established community spouse resource allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Optional previously established New Mexico CSRA amount from initial "
        "eligibility for a continuing institutional beneficiary under "
        "8.281.500.15(B)(1)(h) and (3)-(5) NMAC. Under New Mexico's rules, an "
        "assessed CSRA persists across calendar-year boundaries on a continuing "
        "case absent a qualifying revision rather than re-indexing to the new "
        "year's federal maximum. When negative (default -1), a multi-month "
        "simulation automatically preserves the federal CSRA computed at the "
        "most recent prior initial-determination month in the simulation, or "
        "falls back to the current-period formula when no prior initial "
        "determination is present."
    )
    reference = "https://www.srca.nm.gov/parts/title08/08.281.0500.html"
