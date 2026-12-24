from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    under_age_limit,
)


class ar_tea_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Arkansas TEA gross earned income before work deductions"
    unit = USD
    definition_period = MONTH
    defined_for = "ar_tea_income_and_resources_count"
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52672&subChapterID=230&subPartID=7993&titleID=20"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea
        child = under_age_limit(person, period, p.eligibility.child_age_limit) | person(
            "ar_tea_qualifying_child", period
        )
        disregarded = (
            p.income.disregards_child_earnings
            & child
            & ~person("ar_tea_minor_parent_is_head", period)
        )
        return where(disregarded, 0, person("tanf_gross_earned_income", period))
