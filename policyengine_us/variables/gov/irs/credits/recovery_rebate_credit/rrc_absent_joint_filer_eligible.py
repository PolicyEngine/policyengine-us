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
    label = "Absent joint filer eligible for the 2020 or 2021 Recovery Rebate Credit"
    documentation = (
        "For 2020, enter YES only if the absent filer is eligible under sections "
        "6428(d) and 6428A(d) and has the number required by sections 6428(g) "
        "and 6428A(g). For 2021, YES requires eligibility under section 6428B(c) "
        "and a qualifying SSN under section 6428B(e)(2). YES cannot override a "
        "listed person's record. Enter NO if the absent filer is ineligible. "
        "NO keeps a listed relative without a tax role from being counted as "
        "the missing filer. Also mark the filer as head and enter false for the "
        "relative's head and spouse roles, because without roles the model can "
        "take an adult relative for the spouse. A relative who files alone "
        "belongs in a separate tax unit. "
        "UNSPECIFIED leaves the model to infer the filers from listed members."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s6428/",
        "https://uscode.house.gov/us/usc/t26/s6428A/",
        "https://uscode.house.gov/us/usc/t26/s6428B/",
    )

    def formula(tax_unit, period, parameters):
        # An answer in another year supplies no information for this return.
        return np.full(tax_unit.count, AbsentJointFilerEligibility.UNSPECIFIED)
