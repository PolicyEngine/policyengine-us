from policyengine_us.model_api import *


class RiMedicaidLtssFacilityType(Enum):
    NURSING_FACILITY = "Nursing facility (average skilled)"
    ICF_IDD = "Intermediate Care Facility for I-DD"
    LONG_TERM_HOSPITAL = "Long-term hospital"


class ri_medicaid_ltss_facility_type(Variable):
    value_type = Enum
    possible_values = RiMedicaidLtssFacilityType
    default_value = RiMedicaidLtssFacilityType.NURSING_FACILITY
    entity = Person
    label = "Rhode Island Medicaid LTSS institutional facility type"
    definition_period = MONTH
    documentation = (
        "Institutional level of care used to select the Rhode Island published "
        "projected monthly private-pay ceiling under 210-RICR-50-00-2 § 2.7(A) "
        "when ri_medicaid_ltss_private_pay_rate is omitted: NURSING_FACILITY "
        "($10,190/month), ICF_IDD ($22,350/month), or LONG_TERM_HOSPITAL "
        "($55,500/month)."
    )
    reference = "https://rules.sos.ri.gov/regulations/part/210-50-00-2"
