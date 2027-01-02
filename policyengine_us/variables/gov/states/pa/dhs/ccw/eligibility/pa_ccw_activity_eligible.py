from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    linked_child_count,
)


class pa_ccw_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Pennsylvania CCW based on activity requirements"
    # YEAR: PA evaluates activity at annual redetermination.
    # Eligibility continues through the 12-month certification period
    # after a break in work, education, or training (55 Pa. Code 3042.19).
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = "https://www.pacodeandbulletin.gov/secure/pacode/data/055/chapter3042/055_3042.pdf#page=15"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.pa.dhs.ccw.activity_requirements
        person = spm_unit.members
        # A link to the working adult accounts for one of a grandparent's
        # own children without making them responsible for the care case.
        in_care = person("pa_ccw_eligible_child", period) & (
            person("childcare_attending_days_per_month", period) > 0
        )
        linked_elsewhere = linked_child_count(person, period, ~in_care)
        is_parent = (
            person("is_tax_unit_head_or_spouse", period)
            | (person("own_children_in_household", period) > linked_elsewhere)
            | (linked_child_count(person, period, in_care) > 0)
        )
        hours_worked = person("weekly_hours_worked", period)
        meets_work_requirement = hours_worked >= p.weekly_hours
        age = person("age", period)
        is_student = person("is_full_time_student", period)
        is_teen_parent_student = is_student & (age < p.teen_parent_max_age)
        # Training combo: employment + education/training combined,
        # with at least 10 hrs/week of work (55 Pa. Code 3042.33).
        meets_training_combo = (
            hours_worked >= p.training_combo_min_work_hours
        ) & is_student
        individually_eligible = (
            meets_work_requirement | is_teen_parent_student | meets_training_combo
        )
        # Fallback for non-derivable activities (job search, DV waiver, etc.)
        fallback = spm_unit("meets_ccdf_activity_test", period)
        # All parents must qualify (55 Pa. Code 3042.33).
        n_parents = spm_unit.sum(is_parent)
        n_qualifying = spm_unit.sum(is_parent & individually_eligible)
        eligible = n_qualifying >= n_parents
        # When only children's bills would create a new payment, a dependent
        # adult may be the unnamed second parent. Keep the zero payment if
        # that adult fails the activity test and only one parent is known.
        if period.start.year >= 2024 and has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period
        ):
            dependent = person("is_tax_unit_dependent", period)
            possible_parent = (
                dependent
                & person("is_adult", period)
                & ~is_parent
                & (linked_elsewhere == 0)
            )
            child_bill = person("pa_ccw_eligible_child", period) & (
                person("pre_subsidy_childcare_expenses", period) > 0
            )
            no_total = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period) == 0
            eligible = eligible & ~(
                (n_parents == 1)
                & no_total
                & spm_unit.any(child_bill)
                & spm_unit.any(possible_parent & ~individually_eligible)
            )
        return eligible | fallback
