from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.dc.dhs.power.dc_power_assistance_unit_size import (
    unemployment_exclusions,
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

    def formula_1999_04_01(spm_unit, period, parameters):
        person = spm_unit.members
        excluded = unemployment_exclusions(person, period)
        tanf_income = spm_unit("dc_tanf_countable_income", period)
        if not excluded.any():
            return tanf_income

        # As in TANF, remove GAC income separately after the unit deductions.
        gac = person("dc_gac_eligible_child", period)
        member = ~excluded & ~person("dc_tanf_receives_ssi", period) & ~gac
        earnings = person("dc_tanf_earned_income_after_disregard_person", period)
        gross = person("dc_tanf_gross_unearned_income", period)
        earned = spm_unit.sum(where(member | gac, earnings, 0))
        unearned = spm_unit.sum(where(member | gac, gross, 0))
        support = spm_unit.sum(
            where(member, person("child_support_received", period), 0)
        )
        p = parameters(period).gov.states.dc.dhs.tanf.income
        unearned = max_(0, unearned - min_(support, p.deductions.child_support))

        excluded_parent = excluded & parent_of_paid_child(
            person, period, excluded=excluded
        )
        deemed = where(
            excluded_parent, deemed_parent_income(person, period, parameters), 0
        )
        income = (
            earned
            + unearned
            + spm_unit.sum(person("dc_tanf_deemed_parent_income", period) + deemed)
            - spm_unit("dc_gac_countable_income", period)
            - spm_unit("dc_tanf_childcare_deduction", period)
        )
        return where(spm_unit.any(excluded), max_(income, 0), tanf_income)
