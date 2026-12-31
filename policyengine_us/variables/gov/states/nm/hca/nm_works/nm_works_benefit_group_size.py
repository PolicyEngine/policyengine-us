from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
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
        name = "nm_works_benefit_group_member"
        member = person(name, period)
        if has_input_for_period(person.simulation, name, period):
            # Core stores false for a person whose membership wasn't entered.
            # Only an entered false takes a person out of an ordinary group.
            pregnancy_only = person.spm_unit("nm_works_pregnancy_only", period)
            member = member | (~reported(person, name, period) & ~pregnancy_only)
        # Respect a supplied SPM size unless the roster excludes someone.
        size = spm_unit("spm_unit_size", period.this_year)
        size = where(spm_unit.all(member), size, spm_unit.sum(member))
        eligible = person("is_citizen_or_legal_immigrant", period.this_year)
        return max_(0, size - spm_unit.sum(member & ~eligible))
