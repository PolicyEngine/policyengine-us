from policyengine_us.model_api import *


class sd_tanf_countable_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF countable unearned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A03.html",
        "https://sdlegislature.gov/api/Rules/Archived/7076.pdf#page=1",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        support_received = add(spm_unit, period, ["child_support_received"])
        return gross_unearned - support_received

    def formula_2009_12_21(spm_unit, period, parameters):
        countable_unearned = sd_tanf_countable_unearned_income.formula(
            spm_unit, period, parameters
        )
        # Treat the general interest input as non-trust interest.
        return countable_unearned - add(spm_unit, period, ["interest_income"])
