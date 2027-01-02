from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._separate_returns import (
    joint_return_amount,
    property_rebate_income,
)


class nm_property_tax_rebate(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico property tax rebate"
    unit = USD
    definition_period = YEAR
    reference = (
        # PDF pages 17-21: NMSA 1978, Section 7-2-18.
        "https://www.nmlegis.gov/Sessions/03%20Regular/FinalVersions/HB0282.pdf#page=17",
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/0558a902-6362-47ca-8e3b-7cca3bc69b9d/2025%20PIT%20Packet_Final.pdf#page=84",
    )
    defined_for = "nm_property_tax_rebate_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.rebates.property_tax
        person = tax_unit.members
        # PIT-RC line 16a includes subsidies paid to the landlord. A tenant's
        # rent before the subsidy already holds their part of it. Divide the rest
        # of the unit's housing assistance among the tenants who have only their
        # own payment entered, by what each of them pays.
        gross_rent = person("pre_subsidy_rent", period)
        paid_rent = person("rent", period)
        has_gross_rent = gross_rent > 0
        counted_subsidy = person.spm_unit.sum(
            where(has_gross_rent, max_(gross_rent - paid_rent, 0), 0)
        )
        subsidy_left = max_(
            person.spm_unit("housing_assistance", period) - counted_subsidy, 0
        )
        net_rent = where(has_gross_rent, 0, paid_rent)
        total_net_rent = person.spm_unit.sum(net_rent)
        share = np.zeros_like(total_net_rent)
        mask = total_net_rent > 0
        share[mask] = net_rent[mask] / total_net_rent[mask]
        tenant_rent = where(has_gross_rent, gross_rent, net_rent + share * subsidy_left)
        # PIT-RC (2021 pp. 60-61, 2024 pp. 85-86, 2025 RC-5) excludes
        # untaxed property, including public housing unless reported taxable.
        # Allocate aid first so no other tenant gets its share.
        if period.start.year >= 2021:
            public = tax_unit.household("is_in_public_housing", period)
            taxed = tax_unit.household("nm_public_housing_pays_property_tax", period)
            taxed_public = public & taxed
            if np.any(taxed_public):
                taxed_share = np.clip(
                    person("nm_property_tax_rebate_taxed_rent_share", period), 0, 1
                )
                tenant_rent = where(
                    tax_unit.project(taxed_public),
                    tenant_rent * taxed_share,
                    tenant_rent,
                )
            rent = where(public & ~taxed, 0, tax_unit.sum(tenant_rent))
        else:
            rent = tax_unit.sum(tenant_rent)
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        qualifying_tax = joint_return_amount(
            tax_unit, period, property_tax + rent * p.rent_rate, same_home=True
        )
        income = property_rebate_income(tax_unit, period, parameters)
        max_liability = p.max_property_tax_liability.calc(income, right=True)
        rebate = max_(0, qualifying_tax - max_liability)
        filing_status = tax_unit("filing_status", period)
        # NMSA 7-2-18(E) and PIT-RC line 17c require separate filers
        # to halve the excess before applying the cap in subsection (H).
        separate = filing_status == filing_status.possible_values.SEPARATE
        rebate_share = where(separate, p.separate_filer_share, 1)
        return min_(rebate_share * rebate, p.max_amount[filing_status])
