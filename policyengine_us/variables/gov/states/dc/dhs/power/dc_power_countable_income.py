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

    # The payment schedule and its size cap start in October 2016.
    def formula_2016_10_01(spm_unit, period, parameters):
        person = spm_unit.members
        excluded = unemployment_exclusions(person, period)
        tanf = spm_unit("dc_tanf_countable_income", period)
        if not excluded.any():
            return tanf

        # Keep TANF's treatment of GAC, student earnings and child support.
        # Remove the recipient's own income before applying the care deduction.
        earnings = person("dc_tanf_earned_income_after_disregard_person", period)
        gross = person("dc_tanf_gross_unearned_income", period)
        support = person("child_support_received", period)
        removed = spm_unit.sum((earnings + gross - support) * excluded)
        parent = excluded & parent_of_paid_child(person, period, excluded)
        deemed = spm_unit.sum(parent * deemed_parent_income(person, period, parameters))
        income = (
            spm_unit("dc_tanf_countable_earned_income", period)
            + spm_unit("dc_tanf_countable_unearned_income", period)
            - spm_unit.sum(person("dc_gac_countable_unearned_income_person", period))
            + spm_unit.sum(person("dc_tanf_deemed_parent_income", period))
            - removed
            + deemed
            - spm_unit("dc_tanf_childcare_deduction", period)
        )
        return where(spm_unit.any(excluded), max_(income, 0), tanf)
