from policyengine_us.model_api import *


class md_tca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland TCA eligible"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.03.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.11.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.12.aspx",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.10.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0903%20Unearned%20Income%2011.22.doc",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0904%20Deductions%20and%20Expenses%20rev%2011.22.1.doc",
    )

    def formula(spm_unit, period, parameters):
        # Must have at least one eligible child (uses federal demographic rules)
        has_children = spm_unit("is_demographic_tanf_eligible", period)

        # Must meet income eligibility
        income_eligible = spm_unit("md_tca_income_eligible", period)

        # Must meet immigration status eligibility (citizen or qualified alien)
        # Per COMAR 07.03.17.09 and 8 USC 1641
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )

        # Must meet child support cooperation requirements
        # Per COMAR 07.03.03.10 and Md. Code, Human Services § 5-312(e)(2)
        child_support_eligible = spm_unit("md_tca_child_support_eligible", period)

        # Note: Per COMAR 07.03.03.12, individual assets are EXCLUDED
        # from TCA eligibility, so no resource test is required.

        return (
            has_children
            & income_eligible
            & immigration_eligible
            & child_support_eligible
        )

    def formula_2022_12_01(spm_unit, period, parameters):
        eligible = md_tca_eligible.formula(spm_unit, period, parameters)
        countable_income = spm_unit("md_tca_countable_income", period)
        grant_standard = spm_unit("md_tca_maximum_benefit", period)
        # Deny or close the case when net countable income equals the standard.
        return eligible & (countable_income != grant_standard)
