from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
)


class mo_tanf_deemed_stepparent_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Missouri TANF deemed stepparent income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-005-45/",
        "https://dssmanuals.mo.gov/wp-content/uploads/2019/04/TA-AppendixB.pdf#page=1",
    )
    defined_for = StateCode.MO

    # Missouri's modeled unearned income sources begin in July 2010.
    def formula_2010_07_01(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        p = parameters(period).gov.states.mo.dss.tanf
        member = person("mo_tanf_is_assistance_unit_member", period)
        parent_flag = "mo_tanf_is_parent_of_dependent_child"
        parent = person(parent_flag, year)
        child = person("mo_tanf_dependent_child", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        tax_dependent = person("is_tax_unit_dependent", year)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        receives_sp_or_sab = person("mo_ssp", period) > 0
        receives_excluded_benefit = receives_ssi | receives_sp_or_sab
        disregard = person("mo_tanf_new_spouse_income_and_assets_disregarded", period)

        # A married parent can have a separate case for their own child.
        # Send deeming to the spouse's case, even when the spouse is payee-only.
        marital_unit = person.marital_unit
        rows = np.arange(person.count)
        first = marital_unit.value_nth_person(0, rows, default=-1)
        second = marital_unit.value_nth_person(1, rows, default=-1)
        spouse = where(first == rows, second, first)
        spm_id = spm_unit.members_entity_id
        receiving_case = spm_id[spouse]
        same_case = spm_id == receiving_case
        household_id = person.household.reference_entity.members_entity_id
        tax_unit_id = person.tax_unit.reference_entity.members_entity_id
        # Named parents across tax units can be missing from the annual
        # parent flag. Honor an explicit flag because the shared links can
        # also name stepparents.
        parent_holder = person.get_holder(parent_flag)
        reported_parent = year in parent_holder.get_input_periods(
            person.simulation.branch_name
        )
        parents = co_resident_parent_indices(person, year)
        parent_in_receiving_case = same_case & parent
        parent_in_own_case = parent.copy()
        for linked_parent in parents:
            different_return = tax_unit_id != tax_unit_id[linked_parent]
            linked_child = (
                child
                & (linked_parent >= 0)
                & (parent[linked_parent] | (different_return & (not reported_parent)))
            )
            in_own_case = linked_child & (spm_id == spm_id[linked_parent])
            in_receiving_case = linked_child & (spm_id == receiving_case[linked_parent])
            parent_in_own_case |= (
                np.bincount(linked_parent[in_own_case], minlength=person.count) > 0
            )
            parent_in_receiving_case |= (
                np.bincount(linked_parent[in_receiving_case], minlength=person.count)
                > 0
            )
        case_parent = parent_in_own_case & (member | receives_excluded_benefit)
        case_has_child = person.spm_unit.any(child)
        married_to_case_parent = (
            (marital_unit.nb_persons() == 2)
            & (household_id == household_id[spouse])
            & case_parent[spouse]
            & case_has_child[spouse]
        )
        stepparent = (
            head_or_spouse
            & ~tax_dependent
            & married_to_case_parent
            & ~(same_case & member)
            & ~parent_in_receiving_case
            & ~receives_excluded_benefit
            & ~disregard
        )

        # Estimate claimability from tax dependents in the stepparent's
        # return and co-resident tax dependents who name this stepparent as
        # a parent. A reported count also covers other claimable relatives.
        dependent_count = np.zeros(person.count, dtype=int)
        for dependent in household_member_indices(person):
            in_case = member[dependent] & (spm_id[dependent] == receiving_case)
            same_return = tax_unit_id[dependent] == tax_unit_id
            named_parent = (parents[0][dependent] == rows) | (
                parents[1][dependent] == rows
            )
            dependent_count += (
                (dependent >= 0)
                & tax_dependent[dependent]
                & (same_return | named_parent)
                & ~in_case
            )
        reported_count = person("mo_tanf_stepparent_dependent_count", period)
        size = 1 + where(reported_count >= 0, reported_count, dependent_count)
        need = p.standard_of_need
        table_size = min_(size, need.base_table_max_size)
        allowance = need.amount[table_size] + (
            max_(size - need.base_table_max_size, 0) * need.additional_person_increment
        )

        earned = person("tanf_gross_earned_income", period)
        earned_after_work_expense = max_(earned - p.earned_income_disregard.amount, 0)
        unearned = add(person, period, p.income.sources.unearned)
        court_ordered_support = person(
            "mo_tanf_stepparent_out_of_home_court_ordered_support", period
        )
        dependent_payments = person(
            "mo_tanf_stepparent_out_of_home_dependent_payments", period
        )
        deemed = max_(
            earned_after_work_expense
            + unearned
            - allowance
            - court_ordered_support
            - dependent_payments,
            0,
        )
        return np.bincount(
            receiving_case[stepparent],
            weights=deemed[stepparent],
            minlength=spm_unit.count,
        )
