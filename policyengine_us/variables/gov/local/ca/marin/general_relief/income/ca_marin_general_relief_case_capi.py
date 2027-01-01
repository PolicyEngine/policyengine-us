from policyengine_us.model_api import *


class ca_marin_general_relief_case_capi(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "CAPI paid in the person's own Marin County General Relief case"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = (
        # PDF pages 20-21,24 (Sections 4.6, 4.6.3 and 4.9).
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=20"
    )

    def formula(person, period, parameters):
        # Section 4.6.3 gives unmarried partners separate cases, and Section
        # 4.6.1 counts the income of both spouses.
        # The marital unit includes the applicant and a separately filing
        # spouse. Tax roles also identify spouses without a marital link.
        capi = person("ca_capi_person", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        tax_unit_capi = person.tax_unit.sum(capi * head_or_spouse)
        marital_unit_capi = person.marital_unit.sum(capi)
        return max_(tax_unit_capi, marital_unit_capi)

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.local.ca.marin.general_relief.eligibility
        year = period.this_year
        young = person("age_in_month", period) < p.separate_case_age
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        capi = person("ca_capi_person", period)
        tax_unit_capi = person.tax_unit.sum(capi * head_or_spouse)
        marital_unit_capi = person.marital_unit.sum(capi)
        dependent = person("is_tax_unit_dependent", year)
        # Sections 4.6 and 4.9 count an identified child's CAPI. A tax
        # claim alone does not identify the child. When an older dependent
        # has a separate case, keep the younger dependent's payment in the
        # claimant's case so it is not excluded from both grants.
        separate = (
            dependent
            & ~young
            & person("ca_marin_general_relief_eligible_person", period)
            & (marital_unit_capi == 0)
        )
        partner = person("is_unmarried_partner_of_household_head", year)
        in_claimant_case = (
            dependent
            & young
            & (
                person("is_child_of_tax_head", year)
                | (person.tax_unit.any(separate) & ~partner)
            )
        )
        child_capi = person.tax_unit.sum(capi * in_claimant_case)
        # Older dependents still count the claimant's CAPI but do not
        # share a sibling's income (Section 4.6.3).
        shared = tax_unit_capi + child_capi * (head_or_spouse | in_claimant_case)
        return max_(shared, marital_unit_capi)
