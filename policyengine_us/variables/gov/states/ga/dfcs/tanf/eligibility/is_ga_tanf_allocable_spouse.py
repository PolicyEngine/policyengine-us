from policyengine_us.model_api import *


class is_ga_tanf_allocable_spouse(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Ineligible spouse included in Georgia TANF responsibility budgeting"
    documentation = (
        "Identifies a co-resident spouse who fails the citizenship requirement "
        "and has no countable income to deem to the assistance unit."
    )
    # PDF pages 76, 300-303
    reference = "https://pamms.dhs.ga.gov/dfcs/_exports/tanf-policy-manual.pdf#page=300"
    defined_for = StateCode.GA

    def formula_2025_05_01(person, period, parameters):
        year = period.this_year
        eligible_immigration = person("is_citizen_or_legal_immigrant", year)
        earned = person("ga_tanf_gross_earned_income", period)
        unearned = person("ga_tanf_gross_unearned_income", period)
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        spm = person.spm_unit.reference_entity.members_entity_id
        home = person.household.reference_entity.members_entity_id
        couple = person.marital_unit
        same_unit = (couple.min(spm) == couple.max(spm)) & (
            couple.min(home) == couple.max(home)
        )
        return (
            ~eligible_immigration
            & couple.any(eligible_immigration)
            & same_unit
            & ~receives_ssi
            & (earned == 0)
            & (unearned == 0)
        )
