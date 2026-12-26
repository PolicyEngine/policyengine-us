from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)


def _ky_ssp_one_care_recipient(person, period, spouse):
    # §9(1)(c)2 uses the couple standard. §4(1)(c)3 limits caretaker
    # payments to the spouse who receives the services.
    category = person("ky_ssp_category", period)
    claim_type = person("ky_ssp_claim_type", period)
    care_receivers = person("ky_ssp_care_receivers", period)
    spouse_qualifies_without_care = (
        person("is_ssi_eligible", period)
        & person("is_adult", period)
        & (category == category.possible_values.NONE)
    )
    return (
        (category == category.possible_values.CARETAKER)
        & (claim_type == claim_type.possible_values.COUPLE_ONE_ELIGIBLE)
        & (care_receivers == care_receivers.possible_values.ONE)
        & (spouse >= 0)
        & spouse_qualifies_without_care[np.maximum(spouse, 0)]
    )


class ky_ssp_payment_standard(Variable):
    value_type = float
    entity = Person
    label = "Kentucky SSP payment standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/921/002/015/",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLV.pdf#page=6",
    )

    def formula(person, period, parameters):
        # 921 KAR 2:015 §9: per-person standard of need by category, claim
        # type, and (for CARETAKER) whether one or both spouses receive care.
        # Parameter stores per-person values — see payment_standard.yaml.
        category = person("ky_ssp_category", period)
        claim_type = person("ky_ssp_claim_type", period)
        care_receivers = person("ky_ssp_care_receivers", period)
        p = parameters(period).gov.states.ky.dcbs.ssp.payment_standard
        standard = p[category][claim_type][care_receivers]
        spouse = _ssi_spouse_index(person, period.this_year)
        one_care = _ky_ssp_one_care_recipient(person, period, spouse)
        # Two caretaker spouses share one standard, so an entry of BOTH for
        # one of them covers the couple.
        caretaker = category == category.possible_values.CARETAKER
        enters_both = caretaker & (
            care_receivers == care_receivers.possible_values.BOTH
        )
        both_care = (
            caretaker
            & (claim_type == claim_type.possible_values.COUPLE_BOTH_ELIGIBLE)
            & (spouse >= 0)
            & enters_both[np.maximum(spouse, 0)]
        )
        # The parameter stores half of each couple standard.
        half_standard = p.CARETAKER.COUPLE_BOTH_ELIGIBLE
        return select(
            [one_care, both_care],
            [2 * half_standard.ONE, half_standard.BOTH],
            default=standard,
        )
