from policyengine_us.model_api import *


class child_support_received(Variable):
    value_type = float
    entity = Person
    label = "Child support receipt"
    unit = USD
    documentation = "Annual receipts on the payee. For amounts held for others, enter child_support_for_beneficiary on each beneficiary. Do not repeat the receipt there."
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"


class child_support_for_beneficiary(Variable):
    value_type = float
    entity = Person
    label = "Child support held by another person for this beneficiary"
    documentation = (
        "Annual amount included in a co-resident's child_support_received. "
        "Name the holder if ambiguous. Parent links alone never move money. "
        "Monthly payments use the same share as annual receipts."
    )
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"


class child_support_holder_id(Variable):
    value_type = int
    entity = Person
    label = "Person ID of the co-resident holding this beneficiary's support"
    documentation = "Enter on the beneficiary. Zero leaves the holder unspecified."
    definition_period = YEAR


class child_support_retained(Variable):
    value_type = float
    entity = Person
    label = "Child support belonging to the holder"
    documentation = (
        "The part of the holder's receipts that is not for anyone else at home, "
        "including support for a child who has died. It limits how much "
        "child_support_for_beneficiary can move and does not change the "
        "one-third exclusion."
    )
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"


class child_support_from_resident_parent(Variable):
    value_type = float
    entity = Person
    label = "Child support from a parent living with the beneficiary"
    documentation = (
        "Enter on the beneficiary as part of annual support after allocation."
    )
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"


class child_support_from_absent_parent(Variable):
    value_type = float
    entity = Person
    label = "Child support from a parent living apart from the beneficiary"
    documentation = (
        "Enter on the beneficiary as part of annual support after allocation."
    )
    unit = USD
    definition_period = YEAR
    uprating = "gov.bls.cpi.cpi_u"
