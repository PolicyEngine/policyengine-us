from policyengine_us.model_api import *


def qualifying_filer(person, period):
    # Use the head or a joint spouse as potential owner-claimants under
    # RCW 84.36.381(2). Spouse inference alone can include a dependent.
    head = person("is_tax_unit_head", period)
    is_joint = person.tax_unit("tax_unit_is_joint", period)
    return head | (person("is_tax_unit_spouse", period) & is_joint)


class wa_pte_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for the Washington Senior Citizens and Disabled Persons Property Tax Exemption"
    definition_period = YEAR
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=84.36.381",
        "https://dor.wa.gov/sites/default/files/2022-02/PTExemption_Senior.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        categorical = person("wa_pte_categorical_eligible", period)
        # The income test doesn't single out an owner who is neither head, spouse
        # nor dependent, so test the filers as if that owner weren't named.
        entered = person("wa_pte_claimant", period) & (
            person("is_tax_unit_head_or_spouse", period)
            | person("is_tax_unit_dependent", period)
        )
        claimant = where(
            person.tax_unit.any(entered), entered, qualifying_filer(person, period)
        )
        has_qualifying_claimant = tax_unit.any(categorical & claimant)
        # Owner-occupancy proxy: only homeowners pay real_estate_taxes directly.
        # Ownership is proxied via real_estate_taxes > 0. Per RCW 84.36.381(1)(a),
        # claimant must own and occupy the residence; the proxy may include rare
        # non-ownership cases (e.g., certain leasehold arrangements with property
        # tax obligation) but is sufficient for population-level modeling.
        pays_property_tax = add(tax_unit, period, ["real_estate_taxes"]) > 0
        income_eligible = tax_unit("wa_pte_income_eligible", period)
        return has_qualifying_claimant & pays_property_tax & income_eligible
