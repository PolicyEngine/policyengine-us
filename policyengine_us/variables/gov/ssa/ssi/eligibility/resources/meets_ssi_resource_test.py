from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_monthly_joint_claim,
    _ssi_resource_couple,
    _ssi_spouse_index,
)


class meets_ssi_resource_test(Variable):
    value_type = bool
    entity = Person
    label = "Meets SSI resource test"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1202",
        "https://www.ecfr.gov/current/title-20/section-416.1205",
        "https://secure.ssa.gov/poms.nsf/lnx/0501330110",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.ssa.ssi
        joint_claim = _ssi_monthly_joint_claim(person, period)
        personal_resources = person("ssi_countable_resources", period)
        spousal_deeming = person("is_ssi_spousal_resource_deeming_applies", period)
        spouse_resources = person("ssi_resources_deemed_from_ineligible_spouse", period)
        parent_resources = person("ssi_resources_deemed_from_ineligible_parent", period)
        # Count the two spouses' resources for an eligible couple (20 CFR 416.1205(b)).
        # Compare parental excess separately from whole-cent own and spouse balances.
        spouse = np.maximum(_ssi_spouse_index(person, period), 0)
        combines_spouses = _ssi_resource_couple(person, period)
        own_and_spouse = round_to_cents(
            personal_resources
            + where(combines_spouses, personal_resources[spouse], spouse_resources)
        )
        parental_share = where(combines_spouses, 0, parent_resources)
        # 416.1205(a): an individual living with an ineligible spouse counts
        # 'including the resources of the spouse' against the spouse limit.
        # This applies even when no income is deemed or the spouse owns zero.
        resource_limit = where(
            joint_claim | spousal_deeming,
            p.eligibility.resources.limit.couple,
            p.eligibility.resources.limit.individual,
        )
        return meets_limit_after_deeming(own_and_spouse, parental_share, resource_limit)
