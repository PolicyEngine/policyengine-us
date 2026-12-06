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
        "countable income budget."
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
        # recipient is noncountable in full.
        if np.any(state == states.MA):
            from policyengine_us.tools.ltss_mn_inputs import receives_ssi_for_period

            sim_ci = getattr(person, "simulation", None)
            bn_ci = (
                getattr(sim_ci, "branch_name", "default")
                if sim_ci is not None
                else "default"
            )
            ma_verified_grant = np.zeros(person.count, dtype=bool)
            if sim_ci is not None:
                if "ssi" in sim_ci.tax_benefit_system.variables:
                    _gh = person.get_holder("ssi")
                    if _gh is not None and any(
                        gp == period or gp.contains(period)
                        for gp in _gh.get_input_periods(branch_name=bn_ci)
                    ):
                        ma_verified_grant = ma_verified_grant | (
                            np.asarray(person("ssi", period), dtype=np.float64) > 0.0
                        )
                if "ma_eaedc" in sim_ci.tax_benefit_system.variables:
                    _eh = person.spm_unit.get_holder("ma_eaedc")
                    if _eh is not None and any(
                        gp == period or gp.contains(period)
                        for gp in _eh.get_input_periods(branch_name=bn_ci)
                    ):
                        ma_verified_grant = ma_verified_grant | (
                            np.asarray(
                                person.spm_unit("ma_eaedc", period), dtype=np.float64
                            )
                            > 0.0
                        )
            ma_is_ssi = (state == states.MA) & (
                (person("medicaid_ltss_ssi_income", period) > 0)
                | receives_ssi_for_period(person, period, branch_name=bn_ci)
                | ma_verified_grant
            )
            computed = where(ma_is_ssi, 0, computed)
        override = person("medicaid_ltss_countable_income_override", period)
        return where(override >= 0, override, computed)
