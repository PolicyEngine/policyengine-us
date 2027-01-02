from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)
from policyengine_us.variables.gov.states.va.dss.tanf.eligibility.va_tanf_child_immigration_eligible import (
    _entered_couple,
    _share_a_parent,
)
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_grant_standard import (
    grant_standard,
)
from policyengine_us.variables.gov.states.va.dss.tanf.va_tanf_unit_member import (
    on_ssi,
)


# Virginia TANF Manual 305.4 F.2.c, PDF pages 82–83, dollars per worker per month.
_WORK_ALLOWANCE = 90


class va_tanf_income_deemed_from_ineligible_adults(Variable):
    value_type = float
    entity = SPMUnit
    label = "Income deemed from adults without eligible immigration status for Virginia TANF"
    definition_period = MONTH
    unit = USD
    defined_for = StateCode.VA
    documentation = (
        "Count an excluded adult tax dependent as a parent only when every "
        "grant child names them or the unit has just one person under 18 and "
        "is_mother, is_father or a positive own_children_in_household identifies "
        "them as a parent. Presume other excluded adults are parents "
        "unless all grant children name two distinct other parents or all "
        "name a resident parent whose IDs identify the adult as that parent's "
        "parent or sibling. Do not apply these exclusions when a grant child "
        "names a parent under 18 because Virginia counts the senior parent's "
        "income. Preserve joint filers and entered spouses of a "
        "resident parent. Exclude SSI recipients and child support received. "
        "Deduct work allowances, support paid and the standard for nonmembers "
        "on the parents' returns and their linked minor children outside the grant."
    )
    reference = "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=82"

    # The model has grant standards, and so the allowance below, from 2015.
    def formula_2015(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("va_tanf_unit_member", period)
        limit = parameters(period).gov.states.va.dss.tanf.eligibility.age_limit
        minor = person("age_in_month", period) < limit.non_student
        adult = ~member & ~minor & ~on_ssi(person, period)
        if not np.any(adult):
            return np.zeros(spm_unit.count)
        links = co_resident_parent_indices(person, period)
        parent = _deeming_parents(person, period.this_year, adult, minor, member, links)
        if not np.any(parent):
            return np.zeros(spm_unit.count)

        # Count each excluded person only once, even on a joint return.
        linked = _linked_children(person, links, parent)
        covered = ~member & (person.tax_unit.any(parent) | (minor & linked))
        size = spm_unit.sum(covered).astype(int)
        allowance = grant_standard(spm_unit, period, parameters, size)
        earned = person("tanf_gross_earned_income", period)
        unearned = person("tanf_gross_unearned_income", period)
        support = add(person, period, ["child_support_received"])
        paid = add(person, period, ["child_support_expense", "alimony_expense"])
        net = max_(earned - _WORK_ALLOWANCE, 0) + unearned - support - paid
        return max_(spm_unit.sum(where(parent, net, 0)) - allowance, 0)


def _linked_children(person, links, parent):
    unit = person.spm_unit.reference_entity.members_entity_id
    linked = np.zeros(person.count, dtype=bool)
    for slot in links:
        linked |= (slot >= 0) & (unit[slot] == unit) & parent[slot]
    return linked


def _deeming_parents(person, year, adult, minor, member, links):
    dependent = person("is_tax_unit_dependent", year)
    unit = person.spm_unit
    # Without a name these entries can mean only the one child of the unit.
    identified = (unit.sum(minor) == 1) & (
        person("is_mother", year)
        | person("is_father", year)
        | (person("own_children_in_household", year) > 0)
    )
    first, second = links
    one = person("parent_1_id", year)
    two = person("parent_2_id", year)
    grant_child = minor & member
    # Two distinct IDs settle both slots even if a parent lives elsewhere.
    complete = (one != 0) & (two != 0) & (one != two)
    ruled_out = unit.any(grant_child) & ~unit.any(grant_child & ~complete)
    if not np.any((first >= 0) | (second >= 0)):
        return adult & (~dependent | identified) & ~ruled_out

    row = np.arange(person.count)
    couple = _entered_couple(person, year)
    marriage = person.marital_unit.reference_entity.members_entity_id
    tax = person.tax_unit.reference_entity.members_entity_id
    joint = person.tax_unit("tax_unit_is_joint", year) & ~dependent
    protected = np.zeros(person.count, dtype=bool)
    young = np.zeros(person.count, dtype=bool)
    # Each position represents the same potential parent across a unit.
    # Require a common named parent before using that parent's kinship.
    for resident in group_member_indices(unit):
        names = (resident >= 0) & ((first == resident) | (second == resident))
        named = unit.any(grant_child & names)
        if not np.any(named):
            continue
        # Section 305.4 F.2.a deems a senior parent's income to a parent under 18.
        young |= named & minor[resident]
        married = couple & couple[resident] & (marriage == marriage[resident])
        filing = joint & joint[resident] & (tax == tax[resident])
        protected |= named & ((row == resident) | married | filing)
        common = named & ~unit.any(grant_child & ~names)
        identified |= (row == resident) & common
        grandparent = (first[resident] == row) | (second[resident] == row)
        sibling = _share_a_parent(person, year, row, resident)
        ruled_out |= common & (grandparent | sibling)
    return adult & (~dependent | identified) & (~ruled_out | protected | young)
