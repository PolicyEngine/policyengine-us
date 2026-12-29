from policyengine_us.model_api import *


UNREPORTED_INCOME = int(np.iinfo(np.int32).min)


class wa_eceap_application_family_income_cents(Variable):
    value_type = int
    entity = SPMUnit
    definition_period = MONTH
    default_value = UNREPORTED_INCOME
    defined_for = StateCode.WA
    label = "Verified annual family income in cents for a Washington ECEAP application"
    documentation = (
        "One amount applies to the whole SPM unit. When applicants have "
        "different parents, enter wa_eceap_applicant_income_cents for each "
        "verified family. Shared cents use the unit size and override named income. "
        "Enter the countable family income from the previous calendar year or "
        "previous 12 months as verified for this application. Integer cents "
        "retain precision when adjacent cent amounts share the same float32 "
        "value. For simulations with incomplete prior-year records across "
        "families, enter each family's verified amount. Enter payments "
        "applicable only to an applicant in or adopted from care in "
        "wa_eceap_care_grant_cents."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2024-25-ECEAP-Performance-Standards.pdf#page=50",
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=49",
    )


class wa_eceap_applicant_income_cents(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    default_value = UNREPORTED_INCOME
    defined_for = StateCode.WA
    label = (
        "Verified annual income in cents for one Washington ECEAP applicant's family"
    )
    documentation = (
        "Enter the verified countable annual total for this applicant's family "
        "in the application month, including only its own TANF. Zero is a "
        "verified amount. Enter a size or use the resolved named family. "
        "An unresolved count defaults to the unit size. From July 2021 for "
        "preschool and July 2024 for Birth to Three these cents override shared "
        "income. The family-of-one care rules take priority over either entry."
    )
    reference = wa_eceap_application_family_income_cents.reference
