from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
)


class or_erdc_family_entered(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Oregon ERDC entries include a child count, a parent id or a group number"
    documentation = (
        "True when own_children_in_household, parent_1_id, parent_2_id or "
        "or_erdc_filing_group_override is entered for someone in the SPM unit, "
        "or someone is entered as a parent. "
        "Otherwise nothing tells whether a second adult is a child's other "
        "parent. Then everyone in the SPM unit is one filing group, and the tax "
        "filers are the caretakers."
    )
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        return spm_unit.any(
            person("is_parent", year)
            | has_parent_ids(person, year)
            | (person("or_erdc_filing_group_override", period) >= 0)
        )
