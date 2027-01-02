from policyengine_us.model_api import *


class sd_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "South Dakota TANF countable earned income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:10:03:05",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A05%3A02.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A03%3A06.html",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        member = person("sd_tanf_is_assistance_unit_member", period)
        parent = person("sd_tanf_parent_of_dependent_child", period)
        income = person("sd_tanf_countable_earned_income_person", period)
        child = person("sd_tanf_dependent_child", period)
        count_all = spm_unit(
            "sd_tanf_uses_earlier_rules", period.this_year
        ) | ~spm_unit.any(child)
        return where(
            count_all,
            spm_unit.sum(income),
            spm_unit.sum(where(member | parent, income, 0)),
        )
