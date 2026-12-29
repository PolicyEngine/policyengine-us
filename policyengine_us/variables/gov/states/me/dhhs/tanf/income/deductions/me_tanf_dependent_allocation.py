from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.tanf._maine_tanf_standard import (
    chart_amount,
    chart_child,
)


class me_tanf_dependent_allocation(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maine TANF dependent allocation after the ordinary earnings disregard"
    unit = USD
    definition_period = MONTH
    reference = "https://www1.maine.gov/dhhs/sites/maine.gov.dhhs/files/rule-2024-10/TANF%20120A%20Rule%20Pages%20%28TC%29.pdf"
    defined_for = StateCode.ME

    def formula_2019_10_01(spm_unit, period, parameters):
        earned = spm_unit.members(
            "me_tanf_earned_income_after_disregard_person", period
        )
        return dependent_allocation(spm_unit, period, parameters, earned)


def dependent_allocation(spm_unit, period, parameters, earned=None):
    """Rule 120A IV B(4)(a). Without earnings, return the unearned portion."""
    person = spm_unit.members
    year = period.this_year
    member = person("me_tanf_is_assistance_unit_member", period)
    excluded_status = ~person("me_tanf_immigration_eligible_person", period)
    supported = (
        ~member
        & ~person("me_tanf_excluded_from_assistance_group", period)
        & (
            excluded_status
            | person("receives_ssi", period)
            | (person("ssi", period) > 0)
        )
    )
    if not np.any(supported):
        return np.zeros(spm_unit.count)

    # Split returns crossing SPM units, and count each dependent just once
    # even when two participating adults are responsible for the child.
    units = spm_unit.members_entity_id
    returns = person.tax_unit.reference_entity.members_entity_id
    _, first, group = np.unique(
        np.stack((units, returns), axis=1),
        axis=0,
        return_index=True,
        return_inverse=True,
    )

    def total(values):
        return np.bincount(group, weights=values)

    gov = parameters(period).gov
    tanf = gov.states.me.dhhs.tanf
    limit = gov.hhs.tanf.cash.eligibility.age_limit
    filer = person("is_tax_unit_head_or_spouse", year)
    adult = member & filer & (person("age", year) >= limit.non_student)
    couple = person.marital_unit
    same_return = couple.min(group) == couple.max(group)
    same_unit = couple.min(units) == couple.max(units)
    spouse = (
        supported
        & (couple.nb_persons() == 2)
        & couple.any(adult)
        & same_unit
        & (same_return | excluded_status)
    )
    parents_elsewhere = (
        (person("parent_1_id", year) != 0)
        & (person("parent_2_id", year) != 0)
        & (person("co_resident_parent_1_index", year) < 0)
        & (person("co_resident_parent_2_index", year) < 0)
    )
    child = (
        supported & ~spouse & chart_child(person, period, limit) & ~parents_elsewhere
    )
    # Charge the need to the participating adult's return even when
    # the excluded spouse files separately.
    has_spouse = total(adult & couple.any(spouse)) > 0
    parent = adult & ~person("is_grandparent_raising_grandchild", year)
    responsible = parent | (adult & has_spouse[group])
    children = total(child) * (total(parent) > 0)
    size = children.astype(int) + has_spouse
    need = chart_amount(tanf, tanf.standard_of_need, size, ~has_spouse)

    # Use the same unearned portion in both comparisons. Only the balance
    # can reduce earnings after the ordinary or Step disregard, before care.
    income = (
        person("me_tanf_gross_unearned_income", period)
        - person("child_support_received", year) / 12
    )
    if earned is not None:
        income = income + earned
    allocated = min_(need, total(where(responsible, max_(income, 0), 0)))
    return np.bincount(units[first], weights=allocated, minlength=spm_unit.count)
