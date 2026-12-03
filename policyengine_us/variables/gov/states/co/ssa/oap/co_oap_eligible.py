from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.co.ssa.oap._spouses import (
    co_oap_couple_total,
    co_oap_has_separation_decree,
    co_oap_is_married,
)


class co_oap_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Colorado Old Age Pension Eligible"
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        "https://www.coloradosos.gov/CCR/GenerateRulePdf.do?ruleVersionId=10694#page=35"
    )

    def formula(person, period, parameters):
        # Sections 3.520.63(D) and 3.520.72(C) exclude a legally separated
        # spouse's sole property. Either spouse can report the decree.
        couple_separated = co_oap_has_separation_decree(person, period)
        own_assets = person("ssi_countable_resources", period)
        couple_assets = co_oap_couple_total(person, period, own_assets)
        assets = round_to_cents(where(couple_separated, own_assets, couple_assets))
        married = ~couple_separated & (
            co_oap_is_married(person, period) | person("ssi_claim_is_joint", period)
        )
        p = parameters(period).gov.states.co.ssa.oap
        asset_limit = where(married, p.resources.couple, p.resources.single)
        # Section 3.520.71(A)(1) requires resources below the limit.
        below_asset_limit = where(
            married | couple_separated, assets < asset_limit, assets <= asset_limit
        )
        age = person("age", period)
        in_age_range = p.age_range.calc(age)
        return below_asset_limit & in_age_range
