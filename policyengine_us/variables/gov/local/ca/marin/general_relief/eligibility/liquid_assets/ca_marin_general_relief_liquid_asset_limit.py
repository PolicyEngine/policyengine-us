from policyengine_us.model_api import *


def has_married_case(spm_unit, period):
    """Whether the General Relief case of this home is a married couple's.

    Use the spouses' residence this month when only they can apply.
    With another applicant the shared limit still follows tax filing.
    In 2026, if that adult owns $700, joint filers and the adult can
    receive $6,138 instead of $3,816. Separate filers with another
    applicant still face the single limit even if the spouses own it.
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
    paired = marital_unit.nb_persons() == 2
    spouse = paired & (marital_unit.sum(here) == 2)
    applicant = person("ca_marin_general_relief_eligible_person", period)
    other_applicant = spm_unit.any(
        paired & (person.spm_unit.sum(applicant) > marital_unit.sum(applicant))
    )
    return where(
        other_applicant,
        spm_unit("spm_unit_is_married", year),
        spm_unit.any(spouse & applicant),
    )


class ca_marin_general_relief_liquid_asset_limit(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    label = "Limit for the Marin County General Relief liquid asset requirements"
    documentation = has_married_case.__doc__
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
