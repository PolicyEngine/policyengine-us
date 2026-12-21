from policyengine_us.model_api import *


class nv_medicaid_ltss_separate_qit_countable_distributions(Variable):
    value_type = float
    entity = Person
    label = "Nevada legally separate countable QIT distributions"
    unit = USD
    definition_period = MONTH
    default_value = -1
    documentation = (
        "Portion of an applicant's monthly countable QIT withdrawals "
        "(medicaid_ltss_qit_countable_distributions under NV MAM F-530) that "
        "is legally separate income included in "
        "medicaid_ltss_applicant_separate_income under NRS § 123.130. When "
        "explicitly supplied (>= 0, including 0 for community-property "
        "withdrawals), the screen subtracts only this separate-withdrawal "
        "portion from separate income when inferring pre-QIT community "
        "unearned funding capacity. The default -1 fails closed by assuming "
        "countable QIT withdrawals up to separate income are legally separate "
        "so unspecified withdrawal character never shifts community QIT "
        "deposits into separate income to create a false pass. A monthly "
        "formula resets this input to -1 in unspecified months."
    )
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/medical/F-500_-_Treatment_of_Trusts.pdf#page=5",
        "https://www.leg.state.nv.us/NRS/NRS-123.html#NRS123Sec130",
        "https://www.nevadamedicaid.nv.gov/uploadedFiles/dhcfpnvgov/content/Resources/AdminSupport/Manuals/MSP/Sec2/Section2-6AttachmentASupplement14.pdf",
    )

    def formula(person, period, parameters):
        return -1
