from policyengine_us.model_api import *


def has_married_case(spm_unit, period):
    """Whether the General Relief case of this home is a married couple's.

    Spouses share a tax unit, or a marital unit if they file separately.
    Both must be in this SPM unit, one of them must be able to apply, and
    nobody outside the couple may be an applicant too: that person has a
    case of their own with the limit for one.
    """
    person = spm_unit.members
    spm_unit_id = person.spm_unit.reference_entity.members_entity_id
    marital_unit = person.marital_unit
    here = marital_unit.max(spm_unit_id) == spm_unit_id
    spouse = (marital_unit.nb_persons() == 2) & (marital_unit.sum(here) == 2)
    applicant = person("ca_marin_general_relief_eligible_person", period)
    two_returns = spm_unit.any(spouse & applicant) & ~spm_unit.any(applicant & ~spouse)
    return spm_unit("spm_unit_is_married", period.this_year) | two_returns


class ca_marin_general_relief_liquid_asset_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    label = "Limit for the Marin County General Relief liquid asset requirements"
    defined_for = "in_marin"
    reference = (
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=22",
        "https://www.marincounty.gov/news-releases/county-general-relief-transitions-board-approved-standards-aid-regulations",
        "https://hhs.marincounty.gov/services/get-cash-assistance-myself-general-relief/general-relief-cash-assistance",
    )

    def formula(spm_unit, period, parameters):
        # Month-defined so the July 1, 2025 increase ($200/$400 -> $400/$800) is
        # applied from that month, instead of being masked by the January value
        # a year-defined parameter lookup would read for all of 2025.
        married = has_married_case(spm_unit, period)
        p = parameters(
            period
        ).gov.local.ca.marin.general_relief.eligibility.limit.liquid_assets
        return where(married, p.married, p.single)
