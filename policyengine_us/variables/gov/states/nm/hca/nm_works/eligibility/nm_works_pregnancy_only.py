from policyengine_us.model_api import *


class nm_works_pregnancy_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works benefit group qualifies through pregnancy alone"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.102.0400.html",
        # PDF pages 14 and 16.
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=14",
    )

    def formula_2024_07_01(spm_unit, period):
        person = spm_unit.members
        # State plan 9.3 and 9.4: only a child who can join the group counts.
        child = person("nm_works_dependent_child_eligible", period) & person(
            "is_citizen_or_legal_immigrant", period.this_year
        )
        pregnancy = person("nm_works_qualifying_pregnancy", period)
        return spm_unit.any(pregnancy) & ~spm_unit.any(child)
