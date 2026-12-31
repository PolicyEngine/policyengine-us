from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


class mi_ccap_authorized_hours(Variable):
    value_type = float
    entity = SPMUnit
    unit = "hour"
    definition_period = MONTH
    defined_for = StateCode.MI
    label = "Michigan CDC authorized hours per two-week pay period"
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/703.pdf#page=4",
        # PDF pages 1-2
        "https://mdhhs-pres-prod.michigan.gov/olmweb/EXF/BP/Public/BEM/710.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # BEM 710 p.1: biweekly need hours = activity hours over the two-week
        # pay period, plus 10 hours of travel time per pay period for each
        # parent with a need reason, rounded up to the next whole hour. We read
        # hours before labor supply responses to avoid a circular dependency
        # with the labor supply model, and we don't track meal periods,
        # study/lab time, or multiple need reasons per parent at the moment.
        p = parameters(period).gov.states.mi.mdhhs.ccap
        person = spm_unit.members
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
        biweekly_hours = weekly_hours * 2
        travel = where(
            biweekly_hours > 0, p.authorized_hours.travel_hours_per_pay_period, 0
        )
        need_per_parent = np.ceil(biweekly_hours + travel)
        # BEM 710 p.2: for two-parent households, authorize on the parent with
        # the highest need hours (effective 2024-11-03). Heads and spouses
        # stand in for parents when relationships are unresolved.
        head_spouse_need = where(is_head_or_spouse, need_per_parent, 0)
        if p.two_parent_uses_highest_hours:
            if p.eligibility.child_specific_payments:
                # BEM 703 p. 4 identifies parents separately for each child.
                # Children with different parents still share one maximum
                # across their parents, including adult tax dependents.
                year = period.this_year
                outside = person("mi_ccap_is_outside_program_group", period)
                in_care = person("mi_ccap_child_in_care", period)
                adult = ~outside & (person("age", year) >= 18)
                linked_parent = adult & is_parent_of_child_in_spm_unit(
                    person, year, in_care
                )
                # A stepparent counts too, but not a couple paired by age alone.
                couple = person.marital_unit
                stepparent = adult & couple.any(linked_parent)
                stepparent &= ~couple("is_couple_inferred_from_ages", year)
                filer = ~outside & is_head_or_spouse
                parent = filer | linked_parent | stepparent
                # Work hours cannot measure school or protective services.
                # Keep the unit maximum if any parent's hours are incomplete.
                # An entry of is_full_time_student for one person hides the
                # school of everybody without one, so read its inputs too.
                school = [
                    "is_full_time_student",
                    "is_full_time_college_student",
                    "is_in_secondary_school",
                ]
                measured = (
                    (weekly_hours > 0)
                    & (add(person, year, school) == 0)
                    & ~person("receives_or_needs_protective_services", year)
                )
                # A parent may be a dependent on the return of a relative
                # who left the program group. The shared maximum fits such a
                # parent only if every child in care has the same parents.
                every_child = linked_child_count(
                    person, year, in_care
                ) == person.spm_unit.sum(in_care)
                same_parents = spm_unit.any(linked_parent) & ~spm_unit.any(
                    linked_parent & ~every_child
                )
                use_parent_hours = (
                    spm_unit.any(outside)
                    & (spm_unit.any(filer) | same_parents)
                    & ~spm_unit.any(parent & ~measured)
                )
                head_spouse_need = where(
                    spm_unit.project(use_parent_hours),
                    where(parent, need_per_parent, 0),
                    head_spouse_need,
                )
            need_hours = spm_unit.max(head_spouse_need)
        else:  # noqa
            # Prior rule (before 2024-11-03): authorize on the fewest hours.
            need_hours = spm_unit.min(where(is_head_or_spouse, need_per_parent, np.inf))
        return p.authorized_hours.tiers.calc(need_hours)
