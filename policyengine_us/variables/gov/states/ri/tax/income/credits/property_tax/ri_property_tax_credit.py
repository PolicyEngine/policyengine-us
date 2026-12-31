from policyengine_us.model_api import *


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
        # R.I. Gen. Laws 44-33-9(1) keys the percentage to household size
        # (RI-1040H line 1f), counting everyone in the dwelling unit.
        household_size = tax_unit.household("household_size", period)
        household_income_percent = where(
            household_size == 1,
            p.rate.one_person.calc(household_income),
            p.rate.multiple_people.calc(household_income),
        )
        threshold = household_income_percent * household_income
        property_tax = add(tax_unit, period, ["real_estate_taxes"])
        rent = add(tax_unit, period, ["rent"])
        # Section 44-33-16 excludes only assistance spent on each expense.
        tax_assistance = tax_unit("ri_property_tax_paid_from_assistance", period)
        rent_assistance = tax_unit("ri_rent_paid_from_assistance", period)
        net_tax = max_(property_tax - max_(tax_assistance, 0), 0)
        net_rent = max_(rent - max_(rent_assistance, 0), 0)
        # Each tax unit adds its own costs once, through its head.
        person = tax_unit.members
        head = person("is_tax_unit_head", period)

        def household_total(amount):
            own = tax_unit.project(amount) * head
            return tax_unit.sum(person.household.sum(own) * head)

        # Section 44-33-3(1), (8) and (9): the claimant is a homeowner or
        # renter, and the property tax or rent of the claimant's household
        # counts. Rent beside an owner stays in the home or comes from a roomer,
        # whom (5) leaves out, so an owner's claim takes no rent of others and a
        # renter's no property tax.
        household_tax = where(property_tax > 0, household_total(net_tax), 0)
        household_rent = where(rent > 0, household_total(net_rent), 0)
        household_costs = household_tax + household_rent * p.rate.rent
        uncapped_credit = max_(household_costs - threshold, 0)
        return min_(uncapped_credit, p.max_amount)
