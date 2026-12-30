from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_countable_rent(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rent counted for the Pennsylvania Property Tax/Rent Rebate"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.PA
    documentation = (
        "Schedule D excludes rent paid during the claimant's cash public "
        "assistance months, which exclude SSI and Pennsylvania's SSP. "
        "The model spreads annual rent evenly unless the claimant enters "
        "pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months."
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

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        months = np.clip(
            person("pa_property_tax_or_rent_rebate_public_assistance_months", period),
            0,
            MONTHS_IN_YEAR,
        )
        claimant_eligible = person(
            "pa_property_tax_or_rent_rebate_claimant_eligible", period
        )
        rent = tax_unit.project(add(tax_unit, period, ["rent"]))
        assistance_rent = person(
            "pa_property_tax_or_rent_rebate_rent_paid_in_public_assistance_months",
            period,
        )
        countable_rent = where(
            assistance_rent >= 0,
            max_(0, rent - assistance_rent),
            rent * (MONTHS_IN_YEAR - months) / MONTHS_IN_YEAR,
        )
        # Either qualifying spouse may claim under section 1305(d)(2).
        can_claim = claimant_eligible & (months < MONTHS_IN_YEAR)
        p = parameters(period).gov.states.pa.tax.property.property_tax_or_rent_rebate
        income = tax_unit("pa_property_tax_or_rent_rebate_income", period)
        claimed_rent = tax_unit.max(where(can_claim, countable_rent, 0))
        return where(income <= p.rent_income_limit, claimed_rent, 0)
