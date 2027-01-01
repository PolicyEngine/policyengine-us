from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ri_property_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit"
    unit = USD
    definition_period = YEAR
    reference = "http://webserver.rilin.state.ri.us/Statutes/TITLE44/44-33/44-33-9.htm"
    defined_for = "ri_property_tax_credit_claimant"

    def formula(tax_unit, period, parameters):
        return tax_unit("ri_property_tax_credit_potential", period)


class ri_property_tax_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit before household claimant selection"
    unit = USD
    definition_period = YEAR
    reference = "https://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-9.htm"
    defined_for = "ri_property_tax_credit_eligible"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ri.tax.income.credits.property_tax
        household_income = tax_unit("ri_property_tax_household_income", period)
        # Sections 44-33-3(5) and 44-33-9(1) count each contract separately.
        person = tax_unit.members
        head = person("is_tax_unit_head", period)
        on_contract = tax_unit("ri_property_tax_credit_rents_on_contract", period)
        separate = tax_unit.project(on_contract)
        excluded = person.household.sum(separate)
        household_size = where(
            on_contract,
            tax_unit.nb_persons(),
            tax_unit.household("household_size", period)
            - tax_unit.sum(excluded * head),
        )
        household_income_percent = where(
            household_size == 1,
            p.rate.one_person.calc(household_income),
            p.rate.multiple_people.calc(household_income),
        )
        threshold = household_income_percent * household_income
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        rent = add(tax_unit, period, ["rent"])
        # Section 44-33-3(8)-(9): only homestead costs establish ownership or rent.
        other_tax = tax_unit("ri_property_tax_outside_homestead", period)
        other_rent = tax_unit("ri_rent_outside_homestead", period)
        property_tax = max_(property_tax - max_(other_tax, 0), 0)
        rent = max_(rent - max_(other_rent, 0), 0)
        # Section 44-33-16 excludes only assistance spent on each expense.
        tax_assistance = tax_unit("ri_property_tax_paid_from_assistance", period)
        rent_assistance = tax_unit("ri_rent_paid_from_assistance", period)
        net_tax = max_(property_tax - max_(tax_assistance, 0), 0)
        net_rent = max_(rent - max_(rent_assistance, 0), 0)

        def household_total(amount):
            shared = person.household.sum(tax_unit.project(amount) * head * ~separate)
            return where(on_contract, amount, tax_unit.sum(shared * head))

        # Section 44-33-3(1), (8) and (9): the claimant is a homeowner or
        # renter, and the property tax or rent of the claimant's household
        # counts. Rent beside an owner stays in the home or comes from a roomer,
        # whom (5) leaves out, so an owner's claim takes no rent of others and a
        # renter's no property tax.
        # A qualifying renter cannot claim a nonqualifying spouse's property
        # tax. An explicit eligibility input supplies the claimant decision.
        owner = tax_unit.any(
            person("ri_property_tax_qualifying_filer", period)
            & (person("real_estate_taxes", period) > 0)
        )
        owner |= reported(tax_unit, "ri_property_tax_credit_eligible", period)
        household_tax = where(owner & (property_tax > 0), household_total(net_tax), 0)
        household_rent = where(rent > 0, household_total(net_rent), 0)
        household_costs = household_tax + household_rent * p.rate.rent
        uncapped_credit = max_(household_costs - threshold, 0)
        return min_(uncapped_credit, p.max_amount)
