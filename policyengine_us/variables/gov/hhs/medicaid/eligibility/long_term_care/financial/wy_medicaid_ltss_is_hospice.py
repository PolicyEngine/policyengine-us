from policyengine_us.model_api import *


class wy_medicaid_ltss_is_hospice(Variable):
    value_type = bool
    entity = Person
    label = "Wyoming Medicaid LTSS applicant is on the Hospice Medicaid pathway"
    definition_period = MONTH
    default_value = False
    documentation = (
        "Indicator that an institutionalized Wyoming Medicaid LTSS applicant "
        "is seeking or receiving Hospice Medicaid under WY POL M1001C and "
        "Wyoming Medicaid Rule ch. 18 § 8(c)(iii). Wyoming expressly bars "
        "the use of a Qualified Income Trust (Miller Trust) to establish "
        "eligibility for Hospice Medicaid, so QIT deposit deductions are "
        "disallowed when this flag is true. A monthly formula resets this "
        "flag to False in months where it is not explicitly supplied."
    )
    reference = (
        "https://health.wyo.gov/wp-content/uploads/2025/12/Chapter-18-1.pdf#page=8",
        "https://ecom.wyo.gov/m1000-aged-blind-or-disabled-program/m1001-institutional-related/m1001c-hospice-care",
    )

    def formula(person, period, parameters):
        return False
