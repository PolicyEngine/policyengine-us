from policyengine_us.model_api import *


class medicaid_ltss_applicant_separate_resources(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS applicant legally separate countable resources"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Countable resources included within the applicant's reported "
        "medicaid_ltss_countable_resources that are legally separate "
        "property (such as premarital or inherited assets) under state "
        "community-property law rather than marital community property. "
        "Used by Idaho (IDAPA 16.03.05.764) when evaluating a non-FSI "
        "married couple under the community-property method so only "
        "marital community resources are split 50/50 while each spouse "
        "retains 100% of their legally separate resources. Defaults to zero "
        "and carries forward across months with the same stock-inventory "
        "semantics as medicaid_ltss_individual_countable_resources."
    )
    reference = (
        "https://files.dfm.idaho.gov/dfm-admin-website/rules/current/16/160305.pdf#page=56",
    )
