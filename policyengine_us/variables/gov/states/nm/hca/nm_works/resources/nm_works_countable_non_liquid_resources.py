from policyengine_us.model_api import *


class nm_works_countable_non_liquid_resources(Variable):
    value_type = float
    entity = SPMUnit
    label = "New Mexico Works countable non-liquid resources"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0510.html",
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/hb0122.pdf#page=6",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=20",
    )
    defined_for = StateCode.NM

    def formula(spm_unit, period):
        return max_(spm_unit("nm_works_available_real_estate_equity", period), 0)
