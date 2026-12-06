from policyengine_us.model_api import *


class ct_c4k_family_fee_assessment_date(Variable):
    value_type = date
    entity = SPMUnit
    definition_period = MONTH
    defined_for = StateCode.CT
    label = (
        "Effective date of the current Connecticut Care 4 Kids family fee assessment"
    )
    documentation = (
        "Supply the effective date of the latest application, redetermination, "
        "or fee reassessment after a verified ongoing income decrease. The "
        "assessment month's income and SMI determine the bracket under the "
        "payment month's fee scale. With "
        "no assessment date the model uses the current month."
    )
    reference = (
        "https://www.ctoec.org/forms-documents/c4k-annual-state-median-incomes-transmittal-fy-2025.pdf#page=2",
        "https://www.ctoec.org/care-4-kids-regulations/#parent-fee",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit.filled_array(period.start.date, dtype="datetime64[D]")
