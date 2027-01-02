from policyengine_us.model_api import *


class nm_medical_expenses_not_counted(Variable):
    value_type = float
    entity = Person
    label = "Medical expenses that New Mexico's medical care deduction leaves out"
    unit = USD
    definition_period = YEAR
    documentation = (
        "The part of this person's other_medical_expenses that isn't a medical "
        "care expense under NMSA 7-2-37(C)(4) and (5): treatment outside a "
        "health care facility by somebody who isn't a physician with a New "
        "Mexico license, cosmetic surgery, glasses and other devices that no "
        "such physician prescribed, drugs without a prescription (insulin "
        "counts), and nursing by a nurse without the state's license. The "
        "default of 0 means that all of the care counts. Only New Mexico's "
        "medical care expense deduction reads it."
    )
    # 7-2-37. Deduction; unreimbursed or uncompensated medical care expenses.
    reference = "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503888/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcogJQAaZNlKEIARUSFcAT2gBydRIiEwuBIuVrN23fpABlPKQBCagEoBRADKOAagEEAcgGFHE0jAAI2hSdjExIA"
    defined_for = StateCode.NM
