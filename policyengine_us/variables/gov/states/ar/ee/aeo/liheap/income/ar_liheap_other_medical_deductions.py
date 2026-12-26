from policyengine_us.model_api import *


class ar_liheap_other_medical_deductions(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.AR
    label = "Arkansas LIHEAP medical deductions from Social Security or Railroad Retirement besides Part B"
    documentation = (
        "Annual medical deductions taken out of the person's Social Security "
        "or Railroad Retirement benefit, other than the Medicare Part B "
        "premium: for example, a Part D or Medicare Advantage premium withheld "
        "from the benefit. Leave out the Part B premium, which "
        "medicare_part_b_premium covers, and premiums paid any other way. "
        "Arkansas does not count these deductions as income for a member who is "
        "not eligible for Medicaid and receives Social Security retirement or "
        "disability or Railroad Retirement. Survivor or dependent benefits "
        "alone do not qualify. If social_security is entered as a total "
        "without its components, entering a deduction here confirms that "
        "the total includes retirement or disability benefits."
    )
    reference = (
        # FFY 2026 manual section 4.7.3.
        # PDF page 50
        "https://liheapch.acf.gov/docs/2026/manuals/AR_Manual_2026.pdf#page=50",
        # FFY 2025 manual section 4.7.2, the same rule.
        # PDF page 59
        "https://liheapch.acf.gov/docs/2025/manuals/AR_Manual_2025.pdf#page=59",
    )
