from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_public_assistance_months(Variable):
    value_type = int
    entity = Person
    label = "Months of cash public assistance for the Pennsylvania rent rebate"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.PA
    documentation = (
        "Number of months (0 to 12) this person received cash public assistance "
        "from Pennsylvania's Department of Human Services, such as TANF. "
        "Exclude assistance for a spouse, child or other household member, "
        "as well as food stamps, Medicaid, SSI and Pennsylvania's supplement "
        "to SSI (SSP). PA-1000 line 4 groups SSP with Social Security and SSI. "
        "The model spreads annual rent evenly over the months. If you paid "
        "more or less during assistance months, enter "
        "pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months. "
        "The model does not infer months from TANF or general assistance. "
        "Leaving both entries blank counts the full year's rent and can "
        "overstate a recipient's rebate."
    )
    reference = (
        # Taxpayer Relief Act, section 1304(c)(2)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=22",
        # PDF pages 40, 54
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=40",
    )
