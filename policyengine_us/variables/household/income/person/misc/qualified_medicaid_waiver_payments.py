from policyengine_us.model_api import *


class qualified_medicaid_waiver_payments(Variable):
    value_type = float
    entity = Person
    label = "Qualified Medicaid waiver payments"
    unit = USD
    documentation = (
        "Medicaid waiver payments, including California In-Home Supportive "
        "Services (IHSS) pay, for caring for a person who lives with the "
        "provider in the provider's home. IRS Notice 2014-7 treats them as "
        "difficulty of care payments excludable from gross income under IRC "
        "131, so they stay out of federal and California AGI. Do not also "
        "include them in employment_income. Pay to a provider who lives "
        "elsewhere is taxable wages and belongs in employment_income. Only "
        "the federal and California tax rules read this input; market income "
        "and benefit programs do not."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/131",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.irs.gov/individuals/certain-medicaid-waiver-payments-may-be-excludable-from-income",
        "https://www.ftb.ca.gov/file/personal/income-types/in-home-support-services.html",
    )
