from policyengine_us.model_api import *


class ca_marin_general_relief_case_capi(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "CAPI paid in the person's own Marin County General Relief case"
    definition_period = MONTH
    defined_for = "in_marin"
    reference = (
        # PDF pages 20-21 (Sections 4.6.1 and 4.6.3).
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
