from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    is_parent_of_child_in_spm_unit,
)


class fl_tca_assistance_group_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "Florida TCA assistance group size"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=54",
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=62",
        "https://ffic.myflfamilies.com/manual/2200.pdf",
    )
    documentation = """
    Without a minor child, only the person who qualifies because of pregnancy
    is in the group. DCF leaves the other parent out of it. With a minor child,
    the model excludes SSI recipients (DCF 2220.0409) and children past the
    age limit (2220.0404.01). Identify adult children with parent links or
    is_child_of_tax_head. Age alone cannot distinguish a second parent.
    Income, assets and housing costs
    still come from the whole unit in both cases, because the sources that were
    read don't settle whose income is deemed to a pregnant applicant.
    """
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        minor = person("fl_tca_minor_child", period)
        has_child = spm_unit.any(minor)
        pregnant = spm_unit.members("fl_tca_pregnancy_eligible", period)
        pregnancy_only = ~has_child & spm_unit.any(pregnant)
        receives_ssi = spm_unit.members("receives_ssi", period) | (
            spm_unit.members("ssi", period) > 0
        )
        # Keep a parent of a minor even when they live with their own parent.
        first, second = co_resident_parent_indices(person, year)
        units = spm_unit.members_entity_id
        child = (
            person("is_child_of_tax_head", year)
            | ((first >= 0) & (units[first] == units))
            | ((second >= 0) & (units[second] == units))
        )
        parent = is_parent_of_child_in_spm_unit(person, year, minor)
        over_age = child & ~minor & ~parent & ~pregnant
        size = spm_unit("spm_unit_size", year)
        return where(
            pregnancy_only,
            spm_unit.sum(pregnant & ~receives_ssi),
            max_(size - spm_unit.sum(receives_ssi | over_age), 0),
        )
