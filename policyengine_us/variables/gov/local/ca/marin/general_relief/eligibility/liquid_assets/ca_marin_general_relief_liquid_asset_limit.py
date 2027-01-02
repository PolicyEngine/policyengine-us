from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.marin.general_relief.eligibility.ca_marin_general_relief_separate_spouses import (
    unmarried_cases,
)


def has_married_case(spm_unit, period, parameters):
    """Whether the General Relief case of this home is a married couple's.

    Use spouses' residence this month unless they share a return and
    report living apart all year or a spouse in custody, unless both
    report separation or one has a decree. For two people, separate
    marital units override an inferred tax spouse only from July 2025
    and only if everyone except the head is 22 or older.
    With a two-person marital unit and an eligible applicant outside
    it, the shared limit follows tax filing.
    In 2026, if that adult owns $700, joint filers and the adult can
    receive $6,138 instead of $3,816. Separate filers with another
    applicant still face the single limit even if the spouses own it.
    For two spouses alone on one return, the savings test checks
    individual balances from July when they report six months apart,
    or all year for reported separation without return roles.
    """
    person = spm_unit.members
    year = period.this_year
    spm_unit_id = person.spm_unit.reference_entity.members_entity_id
    marital_unit = person.marital_unit
    household_id = person.household.reference_entity.members_entity_id
    july = person.tax_unit("eitc_spouses_lived_apart_last_six_months", year)
    separated = person("is_separated", year)
    confirmed = marital_unit.all(separated)
    apart_all_year = marital_unit("marital_unit_lived_apart", year) | (
        separated & ~(confirmed & july)
    )
    in_custody = person("is_incarcerated", period)
    decree = person("is_separated_under_decree", year)
    apart = apart_all_year | decree | in_custody
    if period.start.month >= 7:
        apart = apart | july
    # A joint return can still describe a single pooled case for the
    # year. is_separated itself suppresses the inferred tax spouse.
    tax_unit_id = person.tax_unit.reference_entity.members_entity_id
    same_return = marital_unit.max(tax_unit_id) == marital_unit.min(tax_unit_id)
    # Custody alone does not establish a separate resident case on a
    # shared return. Keep the pooled limits regardless of its duration.
    keep_joint = (
        same_return
        & marital_unit.any(apart_all_year | in_custody)
        & ~marital_unit.any(decree)
        & ~confirmed
    )
    here = (
        (marital_unit.max(spm_unit_id) == spm_unit_id)
        & (marital_unit.max(household_id) == household_id)
        & (~apart | keep_joint)
    )
    paired = marital_unit.nb_persons() == 2
    spouse = paired & (marital_unit.sum(here) == 2)
    applicant = person("ca_marin_general_relief_eligible_person", period)
    other_applicant = spm_unit.any(
        paired & (person.spm_unit.sum(applicant) > marital_unit.sum(applicant))
    )
    inferred = (
        ~spm_unit.any(paired)
        & spm_unit("spm_unit_is_married", year)
        & ~unmarried_cases(spm_unit, period, parameters)
    )
    return where(
        other_applicant,
        spm_unit("spm_unit_is_married", year),
        spm_unit.any(spouse & applicant) | inferred,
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
        married = has_married_case(spm_unit, period, parameters)
        p = parameters(
            period
        ).gov.local.ca.marin.general_relief.eligibility.limit.liquid_assets
        return where(married, p.married, p.single)
