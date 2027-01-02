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
        "For one shared home, enter each spouse's annual rent share once, "
        "including on separate returns. List spouses together in a marital unit "
        "and unrelated roommates in separate marital units. The couple gets one "
        "claim, normally on the sole qualifying payer's return or the first "
        "listed eligible spouse's return for a tie. If both qualify at different "
        "incomes, select one pa_property_tax_or_rent_rebate_designated_claimant. "
        "PA-1000 Schedule D, line 3: Enter the total rent you and your spouse "
        "paid after housing subsidies during the months you personally received "
        "cash public assistance. Include the rent that children under 18, and "
        "adult dependents who could claim themselves, paid in those months if "
        "they live with you. "
        "Each eligible spouse uses their own assistance "
        "months. If those months match, both spouses enter the same total. "
        "Enter 0 if none of these people paid rent in those months. Leave -1 if "
        "the amount is unknown. If you enter pre_subsidy_rent and receive no "
        "housing subsidy, set takes_up_housing_assistance_if_eligible to false "
        "for your SPM unit. The default of true can subtract estimated housing "
        "assistance from annual rent."
    )
    reference = (
        # 61 Pa. Code §§ 401.41, 401.52 and 401.54
        "https://www.pacodeandbulletin.gov/secure/pacode/data/061/chapter401/s401.41.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/061/chapter401/s401.52.html",
        "https://www.pacodeandbulletin.gov/secure/pacode/data/061/chapter401/s401.54.html",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=11",
        # Taxpayer Relief Act, section 1304(c)(2)
        "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "2025_pa-1000_inst.pdf#page=22",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/revenue/documents/"
        "formsandpublications/formsforindividuals/ptrr/documents/"
        "dfo-03.pdf#page=54",
    )
