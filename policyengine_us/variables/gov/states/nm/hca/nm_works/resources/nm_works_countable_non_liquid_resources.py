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
        "https://www.hca.nm.gov/wp-content/uploads/TANF-Final-State-Plan-2024-to-2026.pdf#page=20",
    )
    defined_for = StateCode.NM

    def formula_2024_07_01(spm_unit, period):
        # 8.102.510.8 and 8.102.510.9(A) NMAC count available real property by equity.
        return spm_unit.household(
            "household_other_real_estate_equity", period.this_year
        )
