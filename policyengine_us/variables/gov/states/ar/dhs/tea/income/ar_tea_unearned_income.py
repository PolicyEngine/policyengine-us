from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    receives_ssi,
)


class ar_tea_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Arkansas TEA unearned income"
    unit = USD
    definition_period = MONTH
    defined_for = "ar_tea_income_and_resources_count"
    reference = "https://codeofarrules.arkansas.gov/Rules/Rule?chapterID=186&levelType=section&partID=792&sectionID=52668&subChapterID=230&subPartID=7993&titleID=20"

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.tea.income
        disregarded = p.disregards_ssi_related_unearned_income & (
            receives_ssi(person, period)
            | person("ar_tea_has_protected_ssi_medicaid", period)
        )
        # Support that a parent on SSI receives for this child is the child's income.
        unearned = add(
            person,
            period,
            ["tanf_gross_unearned_income", "ar_tea_child_support_through_ssi_parent"],
        )
        return where(disregarded, 0, unearned)
