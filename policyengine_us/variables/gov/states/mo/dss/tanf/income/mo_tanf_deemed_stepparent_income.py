from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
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
        parent = person("mo_tanf_is_parent_of_dependent_child", year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        tax_dependent = person("is_tax_unit_dependent", year)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        disregard = p.income.new_spouse_disregard & person(
            "mo_tanf_new_spouse_disregard_applies", period
        )

        marital_unit = person.marital_unit
        spm_id = spm_unit.members_entity_id
        household_id = person.household.reference_entity.members_entity_id
        married_to_unit_parent = (
            (marital_unit.nb_persons() == 2)
            & (marital_unit.min(spm_id) == marital_unit.max(spm_id))
            & (marital_unit.min(household_id) == marital_unit.max(household_id))
            & marital_unit.any(member & parent)
        )
        stepparent = (
            head_or_spouse
            & ~tax_dependent
            & married_to_unit_parent
            & ~member
            & ~parent
            & ~receives_ssi
            & ~disregard
        )

        # Use co-resident tax dependents outside the assistance unit to
        # represent the dependents the stepparent claims or could claim.
        size = np.ones(person.count, dtype=int)
        for dependent in group_member_indices(person.tax_unit):
            in_assistance_unit = member[dependent] & (spm_id[dependent] == spm_id)
            size += (
                (dependent >= 0)
                & (household_id[dependent] == household_id)
                & tax_dependent[dependent]
                & ~in_assistance_unit
            )
        need = p.standard_of_need
        table_size = min_(size, need.base_table_max_size)
        allowance = need.amount[table_size] + (
            max_(size - need.base_table_max_size, 0) * need.additional_person_increment
        )

        earned = person("tanf_gross_earned_income", period)
        earned_after_work_expense = max_(earned - p.earned_income_disregard.amount, 0)
        unearned = add(person, period, p.income.sources.unearned)
        # The support expense inputs represent payments outside the home.
        support = add(person, period, ["child_support_expense", "alimony_expense"])
        deemed = max_(earned_after_work_expense + unearned - allowance - support, 0)
        return spm_unit.sum(where(stepparent, deemed, 0))
