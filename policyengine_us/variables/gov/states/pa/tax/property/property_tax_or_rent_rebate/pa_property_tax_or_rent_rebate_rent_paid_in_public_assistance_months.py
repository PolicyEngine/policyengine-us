from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months(Variable):
    value_type = float
    entity = Person
    label = "Rent paid during cash public assistance months for the Pennsylvania rent rebate"
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.PA
    documentation = (
        "PA-1000 Schedule D, line 3: Total rent you paid during the months "
        "that you received cash public assistance. Enter rent after housing "
        "subsidies, as for rent. Enter 0 if you paid no rent in those months. "
        "The default of -1 means not entered."
    )
    reference = (
        # Taxpayer Relief Act, section 1304(c)(2)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=22",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=54",
    )
