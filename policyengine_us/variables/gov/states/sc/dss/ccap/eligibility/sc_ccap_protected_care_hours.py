from policyengine_us.model_api import *


class sc_ccap_protected_care_hours(Variable):
    value_type = float
    entity = Person
    label = "Authorized weekly South Carolina CCAP care hours during a temporary change"
    definition_period = MONTH
    quantity_type = STOCK
    unit = "hour"
    defined_for = StateCode.SC
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=62",
        "https://www.ecfr.gov/current/title-45/section-98.21#p-98.21(a)(1)(ii)(D)",
    )
    documentation = (
        "Enter the child's approved weekly hours for each month of an existing "
        "standard scholarship protected by a temporary change in parental activity."
    )

    def formula(person, period, parameters):
        # A protection applies only in the months covered by the input.
        return person.empty_array()
