from policyengine_us.model_api import *


class marital_unit_lived_apart(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Spouses in one home lived apart all year"
    definition_period = YEAR
    default_value = False
    documentation = (
        "Whether the two spouses of this marital unit lived apart for the whole "
        "year, although the input puts them in one household. Enter it for a "
        "couple listed together in a marital unit. If no marital units are "
        "listed, the model sets it for two separate filers whose "
        "cohabitating_spouses entries say that they lived apart in this year "
        "and together in another. Each marital unit's entry carries forward "
        "until its own next entry. On a joint return this flag alone does not "
        "exclude the spouse's income from Pennsylvania's rebate. Enter the "
        "spouse's amounts in pa_property_tax_or_rent_rebate_income_while_apart, "
        "pa_property_tax_or_rent_rebate_business_income_while_apart, "
        "pa_property_tax_or_rent_rebate_property_sales_while_apart and "
        "pa_property_tax_or_rent_rebate_death_benefits_while_apart."
    )
