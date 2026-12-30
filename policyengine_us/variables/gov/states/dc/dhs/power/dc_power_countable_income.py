from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.power.dc_power_assistance_unit_size import (
    unemployment_exclusions,
)
from policyengine_us.variables.gov.states.dc.dhs.power.dc_power_unemployment_received import (
    unemployment_pay,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.eligibility.dc_tanf_is_deemed_parent import (
    parent_of_paid_child,
)
from policyengine_us.variables.gov.states.dc.dhs.tanf.income.dc_tanf_deemed_parent_income import (
    deemed_parent_income,
)


class dc_power_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "DC POWER countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.22#(b)(2)",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("dc_tanf_countable_income", period)

    # The payment schedule and its size cap start in October 2016.
    def formula_2016_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        excluded = unemployment_exclusions(person, period)
        # TANF counts a twelfth of the year's unemployment pay. A member with an
        # entry for every month has none in this one, or would be excluded.
        average = person("total_unemployment_compensation", period)
        change = unemployment_pay(person, period) - average
        member = person("dc_tanf_is_assistance_unit_member", period)
        members_change = spm_unit.sum(change * (member & ~excluded))
        tanf = spm_unit("dc_tanf_countable_income", period) + members_change
        if not excluded.any():
            return tanf

        # Both TANF totals already exclude GAC children. Take out the recipient's
        # own income, then let care offset only the earnings that are left.
        earnings = person("dc_tanf_earned_income_after_disregard_person", period)
        gross = person("dc_tanf_gross_unearned_income", period)
        support = person("child_support_received", period)
        earned = spm_unit("dc_tanf_countable_earned_income", period)
        earned = earned - spm_unit.sum(earnings * excluded)
        unearned = spm_unit("dc_tanf_countable_unearned_income", period)
        unearned = unearned - spm_unit.sum((gross - support) * excluded)
        unearned = unearned + members_change
        parent = excluded & parent_of_paid_child(person, period, excluded)
        deemed = spm_unit.sum(
            person("dc_tanf_deemed_parent_income", period)
            + parent * deemed_parent_income(person, period, parameters, change)
        )
        care = spm_unit("dc_tanf_childcare_deduction", period)
        income = max_(earned - care, 0) + unearned + deemed
        return where(spm_unit.any(excluded), max_(income, 0), tanf)
