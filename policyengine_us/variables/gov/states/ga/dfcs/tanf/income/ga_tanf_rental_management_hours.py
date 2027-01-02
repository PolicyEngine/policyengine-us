from policyengine_us.model_api import *


class ga_tanf_rental_management_hours(Variable):
    value_type = float
    entity = Person
    label = "Weekly hours of active rental management for Georgia TANF"
    documentation = (
        "For each rent recipient, enter the weekly hours a case member actively "
        "manages the property producing that person's net rent. For jointly "
        "owned property, report the same management hours on each owner's share."
    )
    unit = "hour"
    definition_period = MONTH
    quantity_type = STOCK
    reference = "https://pamms.dhs.ga.gov/dfcs/tanf/1540/"
    defined_for = StateCode.GA
