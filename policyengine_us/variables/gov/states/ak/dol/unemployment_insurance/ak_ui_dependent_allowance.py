from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._spouses import state_is_married
from policyengine_us.variables.gov.states._ui_dependent_allowance import parent_id_links
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_has_parent_ids,
    household_member_indices,
)
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_benefit_amount import (
    prior_schedule_date,
    uses_prior_schedule,
)


def _family_pair(person, year, filer, dependent):
    """A two-person marital unit can group a filer and dependent or siblings."""
    group = person.marital_unit
    pair = group.nb_persons() == 2
    # For a pair, subtracting one's own row leaves the other member's row.
    row = np.arange(person.count)
    other = np.where(pair, group.sum(row) - row, 0).astype(int)
    unit = person.tax_unit.reference_entity.members_entity_id
    claims = (unit == unit[other]) & (
        (dependent & filer[other]) | (filer & dependent[other])
    )
    first = person("parent_1_id", year)
    second = person("parent_2_id", year)
    siblings = ((first != 0) & ((first == first[other]) | (first == second[other]))) | (
        (second != 0) & ((second == first[other]) | (second == second[other]))
    )
    return pair & (claims | siblings)


def dependent_count(person, period, p):
    tax_unit = person.tax_unit
    year = period.this_year
    age = person("age", year)
    filer = person("is_tax_unit_head_or_spouse", year)
    dependent = person("is_tax_unit_dependent", year)
    family = _family_pair(person, year, filer, dependent)
    status = tax_unit("filing_status", year)
    married_return = (
        tax_unit("tax_unit_married", year)
        | (status == status.possible_values.JOINT)
        | (status == status.possible_values.SEPARATE)
    )
    # AS 23.20.350(g) and Benefit Policy Manual, Miscellaneous 120.
    married = (
        (state_is_married(person, year) & ~family)
        | person("is_separated", year)
        | (filer & married_return)
    )
    child = (age < p.child_age_limit) & ~married
    first, second = co_resident_parent_indices(person, period)
    at_home = (first >= 0) | (second >= 0)
    _, other_parents = parent_id_links(person, period, count_open_links=True)
    on_return = child & dependent & ~(at_home & other_parents)
    claimant_count = where(filer, tax_unit.sum(on_return), 0)

    # Add each linked child only to parents who did not count them above.
    unit = tax_unit.reference_entity.members_entity_id
    for parent in (first, second):
        counted = on_return & filer[parent] & (unit == unit[parent])
        extra = child & (parent >= 0) & ~counted
        claimant_count = claimant_count + np.bincount(
            parent[extra], minlength=person.count
        )
    # The own-child total includes children already counted on the return.
    # A younger adult or married minor could be part of that total. Use
    # age only to detect ambiguity, never to assign a parent.
    own = person("own_children_in_household", year)
    eligible = person.household.sum(child) - child.astype(int)
    ineligible = np.zeros(person.count, dtype=int)
    for member in household_member_indices(person):
        ineligible += (member >= 0) & ~child[member] & (age[member] < age)
    clear = (ineligible == 0) | (own >= eligible + ineligible)
    use_total = (own > 0) & ~household_has_parent_ids(person, year) & clear
    claimant_count = where(
        use_total, max_(claimant_count, min_(own, eligible)), claimant_count
    )
    entered = person("ak_ui_qualifying_children", period)
    return min_(where(entered >= 0, entered, claimant_count), p.max_dependents)


class ak_ui_dependent_allowance(Variable):
    value_type = float
    entity = Person
    label = "Alaska UI weekly dependent allowance"
    unit = USD
    definition_period = YEAR
    defined_for = "ak_ui_monetarily_eligible"
    reference = (
        "https://www.akleg.gov/basis/statutes.asp#23.20.350",
        "https://labor.alaska.gov/unemployment/policy/Misc.html?q=110626",
        # Sections 11 and 18
        "https://www.akleg.gov/basis/Bill/Text/34?Hsid=HB0302Z",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dol.unemployment_insurance.dependents
        amount = p.amount
        prior = prior_schedule_date(period)
        if prior is not None:
            old = parameters(prior).gov.states.ak.dol.unemployment_insurance.dependents
            amount = where(uses_prior_schedule(person, period), old.amount, amount)
        return dependent_count(person, period, p) * amount
