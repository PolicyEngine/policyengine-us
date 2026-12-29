from policyengine_us.model_api import *


class nc_scca_child_fee_waived(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Parent fee is waived for this child's NC SCCA care"
    defined_for = "nc_scca_cps_eligible"
    reference = (
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-8-CN26-03-Parent-Fees-2-BLACK.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-5-CN-25-3-Establishing-Need-and-Plan-of-Care.pdf#page=15",
    )

    def formula(person, period, parameters):
        referral = person("nc_scca_has_cps_referral", period)
        income_collected = person("nc_scca_cps_fee_income", period) >= 0
        return referral | ~income_collected
