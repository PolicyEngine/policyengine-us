from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.az.hhs.ccap.income.az_ccap_income_limit import (
    excluded_foster_children,
)


class az_ccap_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Arizona Child Care Assistance Program countable income"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        # R6-5-4914(C) income of the people in family size
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=29",
        # R6-5-4914(D)(13) family size for a foster parent's own children
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=30",
        # R6-5-4914(F) countable income; (G)(13) excluded school-age minor
        # earnings; (H) child support paid deduction; (I) whole-dollar
        # rounding, pages 31-32
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=31",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.az.hhs.ccap.income.countable_income
        person = spm_unit.members
        # R6-5-4914(C): count income only for people included in family size.
        included = ~excluded_foster_children(spm_unit, period)
        countable = sum(
            spm_unit.sum(person(source, period) * included) for source in p.sources
        )
        # R6-5-4914(G)(13): exclude the earnings of a child under 18 attending
        # high school / training who is not a minor parent. Minor parents are the
        # head/spouse of their own tax unit, so only non-head/spouse minor students
        # are excluded here.
        is_child = person("is_child", period.this_year)
        is_student = person("is_full_time_student", period.this_year)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        is_excluded_minor = included & is_child & is_student & ~is_head_or_spouse
        minor_earnings = (
            person("employment_income", period)
            + person("self_employment_income", period)
            + person("sstb_self_employment_income", period)
            + person("farm_operations_income", period)
        ) * is_excluded_minor
        # R6-5-4914(H): deduct legally mandated child support paid for dependents
        # residing outside the household.
        child_support_paid = spm_unit.sum(
            person("child_support_expense", period) * included
        )
        net = countable - spm_unit.sum(minor_earnings) - child_support_paid
        # R6-5-4914(I): use the whole-dollar amount only, rounded down.
        return np.floor(max_(net, 0))
