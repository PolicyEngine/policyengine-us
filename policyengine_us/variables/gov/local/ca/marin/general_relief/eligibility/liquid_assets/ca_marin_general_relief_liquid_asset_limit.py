from policyengine_us.model_api import *


def has_married_case(spm_unit, period):
    """Whether the General Relief case of this home is a married couple's.

    Both spouses must live here this month, one must be able to apply, and
    nobody outside the couple may be an applicant too: that person has a
    case of their own with the limit for one.
    """
    person = spm_unit.members
    year = period.this_year
    spm_unit_id = person.spm_unit.reference_entity.members_entity_id
    marital_unit = person.marital_unit
    household_id = person.household.reference_entity.members_entity_id
    apart = (
        marital_unit("marital_unit_lived_apart", year)
        | person("is_separated", year)
        | person("is_separated_under_decree", year)
        | person("is_incarcerated", period)
    )
    if period.start.month >= 7:
        apart = apart | person.tax_unit(
            "eitc_spouses_lived_apart_last_six_months", year
        )
    here = (
        (marital_unit.max(spm_unit_id) == spm_unit_id)
        & (marital_unit.max(household_id) == household_id)
        & ~apart
    )
    spouse = (marital_unit.nb_persons() == 2) & (marital_unit.sum(here) == 2)
    applicant = person("ca_marin_general_relief_eligible_person", period)
    return spm_unit.any(spouse & applicant) & ~spm_unit.any(applicant & ~spouse)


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
