from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.pa.dhs.tanf.income.pa_tanf_gross_unearned_income import (
    receives_ssi,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class pa_tanf_excluded_relative(Variable):
    value_type = bool
    entity = Person
    label = "Relative outside Pennsylvania's TANF assistance group"
    definition_period = MONTH
    defined_for = StateCode.PA
    reference = (
        "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter171/s171.21.html",
        "https://www.ecfr.gov/current/title-45/section-260.30",
    )

    def formula(person, period, parameters):
        year = period.this_year
        eligible = person("is_person_demographic_tanf_eligible", period)
        child = eligible & ~person("is_pregnant", period)
        parent = is_parent_of_child_in_spm_unit(
            person, year, child & has_parent_ids(person, year)
        )
        first, second = co_resident_parent_indices(person, year)
        units = person.spm_unit.reference_entity.members_entity_id
        sibling = ((first >= 0) & parent[first] & (units[first] == units)) | (
            (second >= 0) & parent[second] & (units[second] == units)
        )

        # A grown sibling may have a child of their own. A blank count
        # does not rule that out, nor does it override a child's link.
        childless = reported(person, "own_children_in_household", year) & (
            person("own_children_in_household", year) == 0
        )
        # The existing SSI exclusion already removes recipients from size.
        return sibling & childless & ~eligible & ~parent & ~receives_ssi(person, period)
