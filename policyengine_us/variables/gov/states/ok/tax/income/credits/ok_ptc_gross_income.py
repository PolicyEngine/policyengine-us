from policyengine_us.model_api import *


class ok_ptc_gross_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma gross household income for the property tax credit"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Gross household income for the Oklahoma property tax credit (Form "
        "538-H): the sales tax credit's gross household income plus the "
        "elective deferrals of everyone in the household. The sales tax "
        "credit leaves deferred income out (Form 538-S and OAC "
        "710:50-15-96(c)); 68 O.S. 2904(3) and Form 538-H have no such "
        "exclusion."
    )
    reference = (
        # 68 O.S. 2904(3): income "whether such income was taxable or
        # nontaxable", received by all persons occupying the same household.
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93066",
        # 2026 Form 538-H, line 1 and the Part 2 definition of gross
        # household income.
        # PDF pages 1, 3
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/538-H.pdf#page=1",
    )
    defined_for = StateCode.OK

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ok.tax.income.credits.property_tax
        person = tax_unit.members
        deferrals = add(person, period, p.deferred_income_sources)
        # Count the deferrals of every household member, as ok_gross_income
        # counts the other income of everyone in the household.
        household_deferrals = person.household.sum(deferrals)
        return tax_unit("ok_gross_income", period) + tax_unit.value_from_first_person(
            household_deferrals
        )
