from policyengine_us.model_api import *


class md_tca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland TCA eligible"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.03.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.06.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.11.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.12.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.10.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0903%20Unearned%20Income%2011.22.doc",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0904%20Deductions%20and%20Expenses%20rev%2011.22.1.doc",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0300-Technical-Eligibility/0302%20Assistance%20Unit%20Composition%20rev%2011.22%20(1).doc",
    )

    def formula(spm_unit, period, parameters):
        return meets_requirements(spm_unit, period)

    def formula_2022_11(spm_unit, period, parameters):
        return meets_requirements(spm_unit, period, exclude_ssi=True)

    def formula_2022_12_01(spm_unit, period, parameters):
        countable_income = spm_unit("md_tca_countable_income", period)
        grant_standard = spm_unit("md_tca_maximum_benefit", period)
        # Deny or close the case when net countable income equals the standard.
        below_standard = countable_income != grant_standard
        return (
            meets_requirements(spm_unit, period, exclude_ssi=True)
            & below_standard
            & ~all_children_undocumented(spm_unit, period)
        )


def all_children_undocumented(spm_unit, period):
    # "There must be a child in the assistance unit unless the only child is" on
    # SSI or unborn (TCA Manual 302.2). An undocumented child can't be in it.
    person = spm_unit.members
    child = person("is_person_demographic_tanf_eligible", period) & ~person(
        "md_tca_excluded_adult_child", period
    )
    immigration_status = person("immigration_status", period.this_year)
    undocumented = immigration_status == immigration_status.possible_values.UNDOCUMENTED
    pregnant = person("is_pregnant", period.this_year)
    return spm_unit.any(child) & ~spm_unit.any(child & (~undocumented | pregnant))


def meets_requirements(spm_unit, period, exclude_ssi=False):
    # Must have at least one eligible child (uses federal demographic rules)
    has_children = spm_unit("is_demographic_tanf_eligible", period)
    person = spm_unit.members
    excluded = person("md_tca_excluded_adult_child", period)
    qualifying = person("is_person_demographic_tanf_eligible", period)
    has_children = has_children & (
        ~spm_unit.any(excluded & qualifying) | spm_unit.any(~excluded & qualifying)
    )

    # Must meet income eligibility
    income_eligible = spm_unit("md_tca_income_eligible", period)

    # Must meet immigration status eligibility (citizen or qualified alien)
    # Per COMAR 07.03.17.09 and 8 USC 1641
    qualified = ~excluded & person("is_citizen_or_legal_immigrant", period.this_year)
    if exclude_ssi:
        qualified = qualified & (person("ssi", period) <= 0)
    immigration_eligible = spm_unit.any(qualified)

    # Must meet child support cooperation requirements
    # Per COMAR 07.03.03.10 and Md. Code, Human Services § 5-312(e)(2)
    child_support_eligible = spm_unit("md_tca_child_support_eligible", period)

    # Note: Per COMAR 07.03.03.12, individual assets are EXCLUDED
    # from TCA eligibility, so no resource test is required.

    return (
        has_children & income_eligible & immigration_eligible & child_support_eligible
    )
