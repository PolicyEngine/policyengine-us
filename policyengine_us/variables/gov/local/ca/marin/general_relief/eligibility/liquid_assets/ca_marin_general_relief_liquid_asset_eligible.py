from policyengine_us.model_api import *
from policyengine_us.variables.gov.local.ca.marin.general_relief.eligibility.ca_marin_general_relief_separate_spouses import (
    monthly_income,
    separate_applicants,
)
from policyengine_us.variables.gov.local.ca.marin.general_relief.income.ca_marin_general_relief_net_income import (
    case_income,
)


class ca_marin_general_relief_liquid_asset_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Eligible for the Marin County General Relief based on the liquid asset requirements"
    defined_for = "in_marin"
    reference = (
        "https://www.marincounty.gov/news-releases/county-general-relief-transitions-board-approved-standards-aid-regulations",
        "https://marin.granicus.com/MetaViewer.php?clip_id=12591&meta_id=1377147&view_id=33#page=22",
    )

    def formula(spm_unit, period, parameters):
        # Month-defined so the limit picks up the mid-year increase. Cash assets
        # are a year-defined stock, so read them with period.this_year to avoid
        # dividing the balance across months.
        year = period.this_year
        person = spm_unit.members
        cash = spm_unit("spm_unit_cash_assets", year)
        # Sections 4.6.3 and 4.7.3: an unmarried housemate is a separate case.
        # A home that entered only a total can't be divided.
        _, included = case_income(spm_unit, year, parameters)
        own = add(person, year, ["bank_account_assets", "stock_assets", "bond_assets"])
        divided = np.isclose(spm_unit.sum(own), cash, rtol=1e-6, atol=0.005)
        separate = spm_unit.any(~included) & divided
        cash = where(separate, np.round(spm_unit.sum(own * included), 2), cash)
        limit = spm_unit("ca_marin_general_relief_liquid_asset_limit", period)
        # A shared return doesn't establish shared savings for separated
        # spouses (sections 4.6 and 4.7.3). Where only the two spouses
        # share the grant, check each balance against the single limit.
        tax = person.tax_unit
        marital_id = person.marital_unit.reference_entity.members_entity_id
        tax_id = tax.reference_entity.members_entity_id
        pair = (
            (spm_unit.nb_persons() == 2)
            & (spm_unit.min(marital_id) == spm_unit.max(marital_id))
            & (spm_unit.min(tax_id) == spm_unit.max(tax_id))
            & spm_unit.all(tax.nb_persons() == 2)
        )
        separated = spm_unit.any(person("is_separated", year)) & ~spm_unit.any(
            tax("eitc_spouses_lived_apart_last_six_months", year)
        )
        apart = separated & ~spm_unit.any(tax("tax_unit_roles_supplied", year))
        limits = parameters(
            period
        ).gov.local.ca.marin.general_relief.eligibility.limit.liquid_assets
        distinct = separate_applicants(spm_unit, period)
        separate_cases = spm_unit("ca_marin_general_relief_separate_spouses", period)
        # With only a total, retain the combined ceiling for two possible
        # recipients. When income rules one out, the other has only one
        # allowance. Personal balances instead follow their owners.
        unknown = distinct & (cash > 0) & ~divided
        if unknown.any():
            single = parameters(period).gov.local.ca.marin.general_relief.amount.single
            both = spm_unit.all(monthly_income(person, year) < single)
            spouses = spm_unit.min(marital_id) == spm_unit.max(marital_id)
            limit = where(unknown & spouses & both, limits.married, limit)
        return where(
            separate_cases & ~unknown,
            spm_unit.min(round_to_cents(own)) <= limits.single,
            where(
                pair & divided & (apart | distinct),
                spm_unit.max(own) <= limits.single,
                cash <= limit,
            ),
        )
