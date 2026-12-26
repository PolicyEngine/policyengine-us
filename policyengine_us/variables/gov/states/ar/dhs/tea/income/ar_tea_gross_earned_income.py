from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    married_filer,
    parent_or_stepparent,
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
        age_limit = p.eligibility.child_age_limit
        child = under_age_limit(person, period, age_limit) | person(
            "ar_tea_qualifying_child", period
        )
        # A married minor parent keeps her earnings, even when the child shows
        # only on her return.
        minor_head = person("ar_tea_minor_parent_is_head", period) | (
            married_filer(person, period, age_limit)
            & parent_or_stepparent(person, period, p.eligibility)
        )
        disregarded = p.income.disregards_child_earnings & child & ~minor_head
        return where(disregarded, 0, person("tanf_gross_earned_income", period))
