from policyengine_us.model_api import *


class ok_faculty_preceptor_credit_awarded(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma faculty preceptor credit awarded for this tax year"
    documentation = (
        "Enter the credit the Oklahoma Health Care Workforce Training "
        "Commission approved for use in this tax year, including any previously "
        "suspended amount it approved this year. Do not include unused credits "
        "established in prior tax years or an award that is still suspended. "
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
