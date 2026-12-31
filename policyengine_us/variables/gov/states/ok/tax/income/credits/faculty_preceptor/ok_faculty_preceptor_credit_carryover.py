from policyengine_us.model_api import *


class ok_faculty_preceptor_credit_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma faculty preceptor credit carried over into this tax year"
    documentation = (
        "Enter previously awarded credit that remains unused and available to "
        "carry forward under 68 O.S. 2357.409(D), excluding expired balances. "
        "The model does not track carryover across returns. "
        "If you did not use the full award, enter the remaining balance here "
        "for the next tax year after subtracting the amount already used. "
        "Enter the amount for each tax year; an amount entered for one year "
        "does not count in another."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.oscn.net/applications/OCISWeb/DeliverDocument.asp?CiteID=495803",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/tax-credits/511-CR.pdf#page=1",
    )
    defined_for = StateCode.OK

    def calculate_output(simulation, variable_name, period):
        # Core carries no entry into a later year for inputs with an output hook.
        return simulation.calculate(variable_name, period)
