from policyengine_us.model_api import *


def school_credit_rent_payers(tax_unit, period):
    person = tax_unit.members
    filing_status = tax_unit("filing_status", period)
    joint = filing_status == filing_status.possible_values.JOINT
    joint_spouse = tax_unit.project(joint) & person("is_tax_unit_spouse", period)
    # A sole filer pays their own rent even when no adult head is inferred.
    sole_filer = tax_unit.project(tax_unit.nb_persons() == 1)
    # Without a head, the one member who isn't a dependent is the filer, such
    # as a parent under 18 with a child.
    head = person("is_tax_unit_head", period)
    non_dependent = ~person("is_tax_unit_dependent", period)
    one_filer = ~tax_unit.any(head) & (tax_unit.sum(non_dependent) == 1)
    filer_without_head = non_dependent & tax_unit.project(one_filer)
    return sole_filer | head | filer_without_head | joint_spouse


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
        rent = person("rent", period)
        # One kind of rent entered alone counts when it covers all of the
        # person's rent, to the cent. Any other partial entry uses the fallback.
        stated_rent = np.round(rent, 2)
        only_without_heat = (with_heat == -1) & (without_heat >= 0)
        only_with_heat = (without_heat == -1) & (with_heat >= 0)
        covers_rent = (only_without_heat & (without_heat >= stated_rent)) | (
            only_with_heat & (with_heat >= stated_rent)
        )
        fallback = max_(rent, 0) * p.rent_fraction
        rent_property_taxes = where(complete | covers_rent, classified, fallback)
        payers = school_credit_rent_payers(tax_unit, period)
        return tax_unit.sum(where(payers, rent_property_taxes, 0))
