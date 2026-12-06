from policyengine_us.model_api import *


class ct_medicaid_ltss_private_pay_facility_rate(Variable):
    value_type = float
    entity = Person
    label = "Connecticut LTCF monthly private-pay rate"
    unit = USD
    definition_period = MONTH
    default_value = 0.0
    documentation = "Optional informational monthly private-pay long-term care facility rate referenced in CT DSS UPM 5520.35(B). Under CMS-approved SPA CT-20-0003 § B.2 and 42 C.F.R. § 435.831(g)(1) (conflict us-ct:medicaid-ltss-projected-facility-rate-medicaid-vs-private), PolicyEngine US projects prospective nursing-facility spend-down expenses strictly at the Medicaid reimbursement rate (medicaid_ltss_cost_of_care), not the private-pay rate. Resets to 0 in unspecified months."
    reference = (
        "https://www.medicaid.gov/medicaid/spa/downloads/CT-20-0003.pdf#page=24",
        "https://portal.ct.gov/-/media/Departments-and-Agencies/DSS/Common-Elements/Uniform-Policy-Manual/552035doc.doc",
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
