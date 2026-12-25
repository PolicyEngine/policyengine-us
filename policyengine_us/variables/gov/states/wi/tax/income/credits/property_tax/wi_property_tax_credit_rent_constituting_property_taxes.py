from policyengine_us.model_api import *


def school_credit_rent_payers(tax_unit, period):
    person = tax_unit.members
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    joint_spouse = tax_unit.project(joint) & person("is_tax_unit_spouse", period)
    # A sole filer pays their own rent even when no adult head is inferred.
    sole_filer = tax_unit.project(tax_unit.nb_persons() == 1)
    return sole_filer | person("is_tax_unit_head", period) | joint_spouse


class wi_property_tax_credit_rent_constituting_property_taxes(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rent constituting property taxes for the Wisconsin school credit"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        "https://docs.legis.wisconsin.gov/2021/statutes/statutes/71.pdf#page=48",
        "https://www.revenue.wi.gov/TaxForms2025/2025-Form1-inst.pdf#page=18",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        with_heat = person("wi_property_tax_credit_rent_with_heat", period)
        without_heat = person("wi_property_tax_credit_rent_without_heat", period)
        complete = (with_heat >= 0) & (without_heat >= 0)
        p = parameters(period).gov.states.wi.tax.income.credits.property_tax
        classified = (
            max_(with_heat, 0) * p.rent_fraction
            + max_(without_heat, 0) * p.rent_fraction_without_heat
        )
        fallback = max_(person("rent", period), 0) * p.rent_fraction
        rent_property_taxes = where(complete, classified, fallback)
        payers = school_credit_rent_payers(tax_unit, period)
        return tax_unit.sum(where(payers, rent_property_taxes, 0))
