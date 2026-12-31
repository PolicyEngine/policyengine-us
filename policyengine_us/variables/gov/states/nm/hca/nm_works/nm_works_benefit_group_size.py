from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


class nm_works_benefit_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "New Mexico Works benefit group size for payment and income standards"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=16",
        "https://www.hca.nm.gov/sites/default/files/wp/TANF-Final-State-Plan-2024-to-2026.pdf#page=19",
    )

    def formula(spm_unit, period):
        # The plan counts only benefit group members for the standard of
        # need. Income and resources have separate attribution rules.
        person = spm_unit.members
        member = person("nm_works_benefit_group_member", period)
        eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        # Core stores false for a person whose membership wasn't entered. Only
        # an entered false takes a person out of an ordinary group.
        entered = reported(person, "nm_works_benefit_group_member", period)
        outside = ~eligible | (entered & ~member)
        # Retain any additional people represented by a supplied unit size.
        size = spm_unit("spm_unit_size", period.this_year)
        pregnancy_only = spm_unit("nm_works_pregnancy_only", period)
        return where(
            pregnancy_only,
            spm_unit.sum(member & eligible),
            max_(0, size - spm_unit.sum(outside)),
        )
