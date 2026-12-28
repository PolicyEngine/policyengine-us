from policyengine_us.model_api import *


class ar_tea_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Arkansas TEA countable income"
    unit = USD
    definition_period = MONTH
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52668&subChapterID=230&subPartID=7993&titleID=20"
    defined_for = StateCode.AR

    adds = ["ar_tea_countable_earned_income", "ar_tea_unearned_income"]
