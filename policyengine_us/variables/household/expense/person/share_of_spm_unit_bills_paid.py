from policyengine_us.model_api import *


class share_of_spm_unit_bills_paid(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Share of the SPM unit's bills that this person pays"
    documentation = (
        "The part, from 0 to 1, that this person pays or is billed for of the "
        "bills that are entered for the whole SPM unit: a mortgage, association "
        "fees, home insurance, child care, other care, a housing cost that is "
        "entered as a total and, in Kentucky, utility bills that count without an "
        "allowance. Rent and property tax are entered for a person and "
        "don't need it. Zero for everyone means that nobody has said who pays. "
        "SNAP reads it when a member is ineligible, and splits evenly the part "
        "that isn't entered for anyone."
    )
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)"
    )
