from policyengine_us.model_api import *


class medicaid_ltss_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable income"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Income for the selected individual or couple budget after each "
        "state's qualified income trust treatment and modeled state income "
        "exclusions. Each spouse supplies their own gross source amounts; "
        "the model computes the combined budget and its exclusions for "
        "states that model couple budgets (Delaware and Texas). States "
        "without a modeled couple budget evaluate the individual "
        "countable income budget. Note that in states whose institutional "
        "eligibility threshold applies post-eligibility / patient-liability "
        "or work-expense deductions (such as Massachusetts's 130 CMR "
        "520.014(A) mandatory payroll withholdings and $11 earned-income "
        "deduction before PNA, or Minnesota/Missouri institutional budgets), "
        "this variable reports gross countable income before those "
        "state-specific operative threshold deductions applied inside "
        "is_medicaid_ltss_income_eligible."
    )
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=67",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        states = state.possible_values
        uses_couple_budget = (
            person("medicaid_ltss_assistance_unit_size", period) == 2
        ) & ((state == states.DE) | (state == states.TX))
        computed = where(
            uses_couple_budget,
            person("medicaid_ltss_couple_countable_income", period),
            person("medicaid_ltss_individual_countable_income", period),
        )
        # 130 CMR 520.015(A): the income of any Massachusetts SSI or EAEDC
        # recipient is noncountable in full (person-level or sole-person SPM unit).
        if np.any(state == states.MA):
            from policyengine_us.tools.ltss_mn_inputs import (
                ma_verified_ssi_and_eaedc_flags,
            )

            sim_ci = getattr(person, "simulation", None)
            bn_ci = (
                getattr(sim_ci, "branch_name", "default")
                if sim_ci is not None
                else "default"
            )
            ma_v_ssi, ma_v_eaedc = ma_verified_ssi_and_eaedc_flags(
                person, period, branch_name=bn_ci
            )
            ma_is_ssi = (state == states.MA) & (ma_v_ssi | ma_v_eaedc)
            computed = where(ma_is_ssi, 0, computed)
        override = person("medicaid_ltss_countable_income_override", period)
        return where(override >= 0, override, computed)
