from policyengine_us.model_api import *


class nm_works_pregnancy_only(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Mexico Works benefit group qualifies through pregnancy alone"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"

    def formula_2024_07_01(spm_unit, period):
        person = spm_unit.members
        return spm_unit.any(
            person("nm_works_qualifying_pregnancy", period)
        ) & ~spm_unit.any(person("nm_works_dependent_child_eligible", period))
