from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.nh.dhhs.fanf.eligibility._family import (
    is_dependent_child,
    is_parent_of_dependent_child,
)
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_child_care_deduction import (
    care_bill_can_lose_cents,
    care_claimant_matters,
)
from policyengine_us.variables.gov.states.nh.dhhs.fanf.income.nh_fanf_countable_income import (
    fanf_gross_income,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class nh_fanf_uses_earlier_rules(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New Hampshire FANF family that keeps the earlier calculation"
    documentation = (
        "Whether the family stays out of the rules on losses, on receipt in the "
        "previous six months and on whole cents of yearly amounts. The model "
        "counts something else about such a family in a way that differs from "
        "the law, or the law or the entries leave it open. One rule repaired "
        "without the other could move the grant further from the lawful amount."
    )
    definition_period = MONTH
    reference = (
        "https://gc.nh.gov/rsa/html/xii/167/167-79.htm",
        "https://gc.nh.gov/rsa/html/xii/167/167-80.htm",
        "https://gc.nh.gov/rsa/html/xii/167/167-81.htm",
        "https://gc.nh.gov/rules/state_agencies/he-w600.html",
    )
    defined_for = StateCode.NH

    def formula(spm_unit, period, parameters):
        if period.start.year < FIRST_MODELED_YEAR:
            # The six-month rule has no parameter for these years.
            return np.ones(spm_unit.count, dtype=bool)
        year = period.this_year
        person = spm_unit.members
        is_child = is_dependent_child(person, period, parameters)
        is_parent = is_parent_of_dependent_child(person, period, parameters)

        # RSA 167:79 II: the group is the children and their parents, "including
        # cohabitating adults who share a minor child". The model counts every
        # member of the family. Without an entry, one adult or one couple are
        # the parents. Adults who aren't a couple count as such only when the
        # children's parent ids name each of them. own_children_in_household
        # doesn't settle it, because a grandparent's own child can be the parent.
        couple = person.marital_unit.reference_entity.members_entity_id
        several_couples = spm_unit.max(where(is_child, -1, couple)) > spm_unit.min(
            where(is_child, np.inf, couple)
        )
        children = spm_unit.project(spm_unit.sum(is_child))
        is_parent_of_all = (children > 0) & (
            linked_child_count(person, year, is_child) == children
        )
        shares_children = ~spm_unit.project(several_couples) | is_parent_of_all
        has_other_adult = spm_unit.any(~is_child & ~(is_parent & shares_children))

        # RSA 167:81 IV(b) and He-W 656.04(c)(8) leave out one vehicle for each
        # parent. The savings test reads no vehicle.
        vehicles = spm_unit.household("household_vehicles_owned", year)
        has_counted_vehicle = vehicles > spm_unit.sum(is_parent)

        # RSA 167:80 IV(b) and (e) and He-W 654.04(a)(5) leave out a student
        # child's earnings and interest and dividends from countable resources.
        # The model counts them, so a loss can hide that. Any child's earnings
        # keep the family out here, in school or not.
        earned = fanf_gross_income(
            person,
            period,
            parameters,
            "tanf_gross_earned_income",
            earlier_rules=False,
        )
        has_income_left_out_by_law = spm_unit.any(
            (is_child & (earned > 0))
            | (person("interest_income", year) > 0)
            | (person("dividend_income", year) > 0)
        )

        # RSA 167:79 V: a person without citizenship or a qualifying status isn't
        # eligible. He-W 600 doesn't say whether the person counts in the group.
        has_ineligible_member = spm_unit.any(
            ~person("is_citizen_or_legal_immigrant", year)
        )

        return (
            spm_unit("nh_fanf_adult_on_ssi", period)
            | has_other_adult
            | has_counted_vehicle
            | has_income_left_out_by_law
            | has_ineligible_member
            | care_claimant_matters(spm_unit, period, parameters)
            | care_bill_can_lose_cents(spm_unit, year)
        )
