from policyengine_us.model_api import *


class medicaid_expects_to_file(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Expects to file a federal tax return for Medicaid household rules"
    documentation = (
        "From January 2014, 42 CFR 435.603(a)(2) and (f) make the expected "
        "return relevant to household composition. Entering false cannot "
        "undo a return the model says the tax unit files."
    )
    reference = "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)"

    def formula(tax_unit, period, parameters):
        return tax_unit("tax_unit_is_filer", period)

    def formula_2014(tax_unit, period, parameters):
        return tax_unit("tax_unit_is_filer", period) | tax_unit(
            "medicaid_applicant_expects_to_file", period
        )
