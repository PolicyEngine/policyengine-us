from policyengine_us.model_api import *


class separate_filer_spouse_exemption_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Spouse exemption allowed on a separate return"
    documentation = (
        "Whether a married filer who does not file jointly can claim an "
        "exemption for the spouse, who is outside this tax unit, because the "
        "spouse had no gross income, files no return and cannot be claimed as "
        "a dependent by another taxpayer. The federal additional standard "
        "deduction for a spouse aged 65 or older or a blind spouse also "
        "uses this entry and requires both spouses in one marital unit."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/151#b",
        # 2026 Form 511 instructions, item F (Exemptions), Spouse.
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf#page=8",
    )
