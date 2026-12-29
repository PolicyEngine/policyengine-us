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
        "entered as a total and, in Georgia and Kentucky, utility bills that count "
        "without an allowance. Enter it for every member who pays a part, an "
        "ineligible student or child included, so that the shares add up to one. "
        "Zero for everyone means that nobody has said who pays. SNAP reads it when "
        "a member is ineligible, and splits evenly the part that isn't entered for "
        "anyone. Rent and property tax don't need it, because they are entered for "
        "the person who pays them. If an ineligible member is billed for the rent or "
        "the tax, SNAP needs it entered for that member."
    )
    unit = "/1"
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)"
    )
