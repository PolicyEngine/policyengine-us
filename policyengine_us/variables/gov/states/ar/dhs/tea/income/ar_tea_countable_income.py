from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea.income._ar_tea_income import (
    countable_unearned_income,
)


class ar_tea_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA countable income"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52668&subChapterID=230&subPartID=7993&titleID=20",
    )
    defined_for = StateCode.AR

    def formula(spm_unit, period, parameters):
        income = parameters(period).gov.states.ar.dhs.tea.income
        earnings = spm_unit("ar_tea_countable_earned_income", period)
        return earnings + countable_unearned_income(spm_unit, period, income)
