from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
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
        joint_claim = person("ssi_claim_is_joint", period)
        personal_resources = person("ssi_countable_resources", period)
        spousal_deeming = person("is_ssi_spousal_resource_deeming_applies", period)
        spouse_resources = person("ssi_resources_deemed_from_ineligible_spouse", period)
        parent_resources = person("ssi_resources_deemed_from_ineligible_parent", period)
        # Count the two spouses' resources for an eligible couple (20 CFR 416.1205(b)).
        # Round summed balances to cents. Add the exact share of parental excess
        # separately (SI 01330.200 B).
        spouse = np.maximum(_ssi_spouse_index(person, period), 0)
        countable_resources = where(
            _ssi_resource_couple(person, period),
            round_to_cents(personal_resources + personal_resources[spouse]),
            round_to_cents(personal_resources + spouse_resources) + parent_resources,
        )
        # 416.1205(a): an individual living with an ineligible spouse counts
        # 'including the resources of the spouse' against the spouse limit.
        # This applies even when no income is deemed or the spouse owns zero.
        resource_limit = where(
            joint_claim | spousal_deeming,
            p.eligibility.resources.limit.couple,
            p.eligibility.resources.limit.individual,
        )
        return countable_resources <= resource_limit
