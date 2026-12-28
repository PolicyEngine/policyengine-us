from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.mt.dhs.tanf.assistance_unit.mt_tanf_payment_eligible_parent import (
    is_tanf_parent,
)


def works_required_hours(person, period, parameters, parent):
    p = parameters(period).gov.states.mt.dhs.tanf.work_requirement.required_hours
    weekly_hours_worked = person("weekly_hours_worked", period.this_year)
    age = person("age_in_month", period)
    is_disabled = person("is_disabled", period.this_year)
    spm_unit = person.spm_unit
    is_youngest_member = person.get_rank(spm_unit, age, spm_unit) == 0
    youngest_age = spm_unit.sum(is_youngest_member * age)

    able_parents = parent & ~is_disabled
    is_two_parent_unit = spm_unit.sum(able_parents) > 1
    # Single-parent hours depend on youngest child's age per the scale parameter.
    # Two-parent hours are a flat requirement per the two_parents parameter.
    required_hours = where(
        is_two_parent_unit,
        p.two_parents.amount,
        p.single_parent.amount.calc(youngest_age),
    )
    return parent & (weekly_hours_worked >= required_hours)


class mt_tanf_is_working(Variable):
    value_type = bool
    entity = Person
    label = "Person is working under the work requirement for Montana Temporary Assistance for Needy Families (TANF)"
    definition_period = MONTH
    reference = "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF705.1.pdf#page=1"
    defined_for = StateCode.MT

    def formula(person, period, parameters):
        # The age limits that tell a parent from an eligible child start in
        # July 2009. Before that, the tax filer and spouse stand in for parents,
        # unless the eligible children are entered.
        if has_input_for_period(person.simulation, "mt_tanf_eligible_child", period):
            parent = is_tanf_parent(person, period)
        else:
            parent = person("is_tax_unit_head_or_spouse", period.this_year)
        return works_required_hours(person, period, parameters, parent)

    def formula_2009_07(person, period, parameters):
        parent = is_tanf_parent(person, period)
        return works_required_hours(person, period, parameters, parent)
