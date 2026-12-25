from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
    _ssi_spouse_index,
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
        # 9 CCR 2503-5, 3.520.72(A): count both spouses' resources even
        # when one spouse cannot join the SSI claim.
        assets = _ssi_couple_total(
            person, period, person("ssi_countable_resources", period)
        )
        has_spouse = _ssi_spouse_index(person, period) >= 0
        couple = has_spouse | person("ssi_claim_is_joint", period)
        p = parameters(period).gov.states.co.ssa.oap
        asset_limit = where(couple, p.resources.couple, p.resources.single)
        # Two stored float32 balances can sum slightly above the exact limit.
        tolerance = min_(np.spacing(asset_limit.astype(np.float32)), 0.005)
        below_asset_limit = assets <= asset_limit + where(has_spouse, tolerance, 0)
        age = person("age", period)
        in_age_range = p.age_range.calc(age)
        return below_asset_limit & in_age_range
