from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import parent_id_links
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)
from policyengine_us.variables.gov.states.ak.dol.unemployment_insurance.ak_ui_weekly_benefit_amount import (
    prior_schedule_date,
    uses_prior_schedule,
)


def dependent_count(person, period, p):
    tax_unit = person.tax_unit
    child = person("age", period.this_year) < p.child_age_limit
    filer = person("is_tax_unit_head_or_spouse", period)
    first, second = co_resident_parent_indices(person, period)
    at_home = (first >= 0) | (second >= 0)
    _, other_parents = parent_id_links(person, period, count_open_links=True)
    on_return = (
        child & person("is_tax_unit_dependent", period) & ~(at_home & other_parents)
    )
    claimant_count = where(filer, tax_unit.sum(on_return), 0)

    # Add each linked child only to parents who did not count them above.
    unit = tax_unit.reference_entity.members_entity_id
    for parent in (first, second):
        counted = on_return & filer[parent] & (unit == unit[parent])
        extra = child & (parent >= 0) & ~counted
        claimant_count = claimant_count + np.bincount(
            parent[extra], minlength=person.count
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
