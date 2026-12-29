from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
)
from policyengine_us.variables.gov.states.me.dhhs.tanf._relationships import (
    returns_with_shared_needs,
    support_groups,
)


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation after the ordinary earnings disregard"
    documentation = (
        "An adult in the grant may reserve their own income for a spouse or "
        "child on SSI in the home. Use the regular need if a spouse is supported "
        "and the child-only need otherwise. A unit income total alone identifies "
        "no responsible adult."
    )
    unit = USD
    definition_period = MONTH
    # Rule 120A, Chapter IV B(4)(a) and E(5).
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf#page=4"
    defined_for = StateCode.ME

    def formula_2019_10_01(spm_unit, period, parameters):
        earned = spm_unit.members(
            "me_tanf_earned_income_after_disregard_person", period
        )
        return dependent_allocation(spm_unit, period, parameters, earned)


def dependent_allocation(spm_unit, period, parameters, earned=None):
    """Without earnings, return just the allocation against unearned income."""
    person = spm_unit.members
    member = person("me_tanf_is_assistance_unit_member", period)
    if np.all(member):
        return np.zeros(spm_unit.count)
    # Only the SSI exclusion supports an allocation under this rule.
    supported = (
        ~member
        & ~person("me_tanf_excluded_from_assistance_group", period)
        & (person("receives_ssi", period) | (person("ssi", period) > 0))
    )
    if not np.any(supported):
        return np.zeros(spm_unit.count)

    # Split returns across homes before matching adults to dependents.
    units = spm_unit.members_entity_id
    returns = returns_with_shared_needs(person, period, units, member, supported)
    _, first, group = np.unique(
        np.stack((units, returns), axis=1),
        axis=0,
        return_index=True,
        return_inverse=True,
    )
    tanf = parameters(period).gov.states.me.dhhs.tanf
    adult = person("age_in_month", period) >= tanf.dependent_child_age_limit.non_student
    responsible, children, spouse, sole_parent = support_groups(
        person, period, group, member, supported, adult
    )
    need = chart_amount(tanf, tanf.standard_of_need, children + spouse, ~spouse)

    # Floor losses before adding earnings. Apply only the unused balance to
    # ordinary or Step earnings, before subtracting household care costs.
    income = person("me_tanf_unearned_income_person", period)
    if earned is not None:
        income = income + earned
    available = np.bincount(group, weights=where(responsible, income, 0))
    # IV E(5). Either parent can cover the shared child's need. Only
    # the other child's own parent can cover the remaining increment.
    split = sole_parent >= 0
    if np.any(split):
        shared_need = chart_amount(
            tanf, tanf.standard_of_need, np.ones_like(children), True
        )
        need = where(split, min_(need, shared_need + income[sole_parent]), need)
    return np.bincount(
        units[first], weights=min_(need, available), minlength=spm_unit.count
    )
