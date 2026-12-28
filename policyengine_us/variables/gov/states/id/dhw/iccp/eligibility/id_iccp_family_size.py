from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


def iccp_family_member(person, period, parameters):
    """Section 104.03 keeps dependent siblings and children eligible for care."""
    year = period.this_year
    included = ~person("id_iccp_outside_family", period)
    first, second = co_resident_parent_indices(person, period)
    if not np.any((first >= 0) | (second >= 0)):
        return included

    # Count each minor once for each distinct parent in the same SPM unit.
    # A missing link must not establish that an adult is everyone's sibling.
    p = parameters(period).gov.states.id.dhw.iccp.income
    minor = person("age", year) < p.child_earnings_age_threshold
    unit = person.spm_unit.reference_entity.members_entity_id
    minors = person.spm_unit.sum(minor)
    counts = np.zeros(person.count, dtype=int)
    for parent in (first, second):
        local = (parent >= 0) & (unit[parent] == unit)
        np.add.at(counts, parent[local & minor], 1)
    common_parent = (minors > 0) & (counts == minors)
    sibling = ((first >= 0) & (unit[first] == unit) & common_parent[first]) | (
        (second >= 0) & (unit[second] == unit) & common_parent[second]
    )
    dependent = person("is_tax_unit_dependent", year)
    eligible = person("id_iccp_eligible_child", period)
    return included & ~(sibling & ~minor & ~dependent & ~eligible)


def iccp_guideline(unit, size, state_group, period, parameters):
    """Preserve entered poverty guidelines when family size is unchanged."""
    standard = unit("spm_unit_fpg", period)
    adjusted = fpg(size, state_group, period.this_year, parameters) / MONTHS_IN_YEAR
    return where(
        size == unit("spm_unit_size", period.this_year),
        standard,
        adjusted.astype(standard.dtype),
    )


class id_iccp_family_size(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.ID
    label = "Family size for the Idaho Child Care Program"
    reference = "https://adminrules.idaho.gov/rules/current/16/160612.pdf"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.id.dhw.iccp.income
        minor = person("age", year) < p.child_earnings_age_threshold
        status = person("immigration_status", year)
        undocumented = status == status.possible_values.UNDOCUMENTED
        # Section 104.06 affects size only. A separate filer with no known
        # children could be an unrelated partner whose income is still counted.
        known = person.tax_unit.any(minor) | person("is_parent", year)
        member = iccp_family_member(person, period, parameters)
        size = spm_unit.sum(member & ~(undocumented & known))
        entered = spm_unit("spm_unit_size", year)
        adjusted = (entered != 0) & (entered != spm_unit.nb_persons())
        return max_(1, where(adjusted, entered, size))
