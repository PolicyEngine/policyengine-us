from policyengine_us.model_api import *


class az_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Arizona TANF income eligible"
    definition_period = MONTH
    reference = "https://www.azleg.gov/ars/46/00292.htm"
    defined_for = StateCode.AZ

    def formula(spm_unit, period, parameters):
        countable_income = spm_unit("az_tanf_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)
        payment_standard = spm_unit("az_tanf_payment_standard", period)

        # Test 1: Needy family test (income <= FPG rate * FPG)
        fpg_rate = spm_unit("az_tanf_fpg_rate", period)
        needy_family_test = countable_income <= fpg_rate * fpg
        # A.R.S. § 46-292(P)–(R). A nonapplying relative's income
        # enters only the family screen. Kinship foster cases are exempt.
        person = spm_unit.members
        children = person("az_tanf_child_only_payment_member", period)
        if np.any(children):
            earned = spm_unit.sum(
                person("az_tanf_earned_income_after_disregard_person", period)
            )
            care = spm_unit("az_tanf_dependent_care_deduction", period)
            unearned = spm_unit.sum(person("az_tanf_unearned_income_person", period))
            family_income = max_(earned - care, 0) + unearned
            rate = parameters(period).gov.states.az.hhs.tanf.income.fpg_limit.non_parent
            foster = person("az_tanf_kinship_foster_child", period)
            foster_only = ~spm_unit.any(children & ~foster)
            needy_family_test = where(
                spm_unit.any(children),
                foster_only | (family_income <= rate * fpg),
                needy_family_test,
            )

        # Test 2: Payment standard test (income <= payment standard)
        payment_standard_test = countable_income <= payment_standard

        return needy_family_test & payment_standard_test
