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
        override = person("medicaid_ltss_countable_income_override", period)
        return where(override >= 0, override, computed)
