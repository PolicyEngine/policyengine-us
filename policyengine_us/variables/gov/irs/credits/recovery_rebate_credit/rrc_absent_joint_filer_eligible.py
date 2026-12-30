from policyengine_us.model_api import *


class AbsentJointFilerEligibility(Enum):
    UNSPECIFIED = "Unspecified"
    YES = "Yes"
    NO = "No"


class rrc_absent_joint_filer_eligible(Variable):
    value_type = Enum
    possible_values = AbsentJointFilerEligibility
    default_value = AbsentJointFilerEligibility.UNSPECIFIED
    entity = TaxUnit
    definition_period = YEAR
    label = "Absent joint filer eligible for the 2021 Recovery Rebate Credit"
    documentation = (
        "Enter YES only if the missing joint filer is eligible under section "
        "6428B(c) and has a qualifying SSN under (e)(2). NO and UNSPECIFIED "
        "add nothing. This answer cannot override a listed person's record."
    )
    reference = "https://uscode.house.gov/us/usc/t26/s6428B/"

    def formula(tax_unit, period, parameters):
        # An answer in another year supplies no information for this return.
        return np.full(tax_unit.count, AbsentJointFilerEligibility.UNSPECIFIED)
