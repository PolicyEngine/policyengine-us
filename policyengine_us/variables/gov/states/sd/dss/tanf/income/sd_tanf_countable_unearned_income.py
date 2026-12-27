from policyengine_us.model_api import *


def unearned_income_without_support(spm_unit, period):
    gross_unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
    support_received = add(spm_unit, period, ["child_support_received"])
    return gross_unearned - support_received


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
        return unearned_income_without_support(spm_unit, period)

    def formula_2009_12_21(spm_unit, period, parameters):
        countable_unearned = unearned_income_without_support(spm_unit, period)
        interest = add(spm_unit.members, period, ["interest_income"])
        non_trust_interest = spm_unit.members("sd_tanf_non_trust_interest", period)
        exempt_interest = min_(max_(non_trust_interest, 0), max_(interest, 0))
        support_received = spm_unit.members("sd_tanf_child_support_received", period)
        return countable_unearned + spm_unit.sum(
            max_(support_received, 0) - exempt_interest
        )
