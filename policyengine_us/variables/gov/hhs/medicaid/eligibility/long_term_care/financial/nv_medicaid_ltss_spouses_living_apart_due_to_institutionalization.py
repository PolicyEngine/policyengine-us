from policyengine_us.model_api import *


class nv_medicaid_ltss_spouses_living_apart_due_to_institutionalization(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Nevada spouses live separate and apart due to institutionalization"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both spouses in a Nevada marital unit are living separate "
        "and apart due to institutionalization (e.g., separate facilities or "
        "separate rooms in an institution when neither spouse is a community "
        "spouse). Under Nevada MAM E-210.3 (p. 4), Equal Division of Income "
        "applies only to spouses who are living separate and apart due to "
        "institutionalization; spouses who share a room (including when only "
        "one requests Medicaid) do not qualify for Equal Division. When "
        "medicaid_ltss_has_community_spouse is True, separation due to "
        "institutionalization is already established. Defaults to false each "
        "month."
    )
    reference = "https://prod.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/E-200_MAABD_Budget_Methodology_Nov_24_ADA.pdf#page=4"

    def formula(marital_unit, period, parameters):
        return False
