from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_countable_rent(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rent counted for the Pennsylvania Property Tax/Rent Rebate"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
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

    def formula_2025_01_01(tax_unit, period, parameters):
        person = tax_unit.members
        months = np.clip(
            person("pa_property_tax_or_rent_rebate_public_assistance_months", period),
            0,
            MONTHS_IN_YEAR,
        )
        claimant_eligible = person(
            "pa_property_tax_or_rent_rebate_claimant_eligible", period
        )
        # Either qualifying spouse can claim. Only the claimant's months count.
        claimant_months = tax_unit.min(where(claimant_eligible, months, MONTHS_IN_YEAR))
        # Spread annual rent evenly across months for Schedule D.
        rent = add(tax_unit, period, ["rent"])
        return rent * (MONTHS_IN_YEAR - claimant_months) / MONTHS_IN_YEAR
