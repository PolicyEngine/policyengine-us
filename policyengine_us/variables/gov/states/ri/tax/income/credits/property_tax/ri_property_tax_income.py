from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class ri_property_tax_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit income of a tax unit's members"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Income as R.I. Gen. Laws 44-33-3(7) defines it, for the members of "
        "one tax unit: federal adjusted gross income plus non-taxable income, "
        "with the business, rental, pass-through and capital losses and the "
        "section 911 amounts that federal AGI subtracts added back. "
        "ri_property_tax_household_income sums it over the household."
    )
    reference = (
        "http://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm",
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-01/2025%201040H_w.pdf#page=2",
    )
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ri.tax.income.credits.property_tax
        # Federal AGI has no loss to add back when a reform repeals the loss
        # deduction.
        sources = without_repealed_deductions(parameters, period, p.income_sources)
        income = add(tax_unit, period, sources)
        # AGI and tax_exempt_social_security together count the full benefit.
        # A total entered on another row can suppress the component sum
        # (policyengine-core#810). Restore only the difference for blank rows.
        person = tax_unit.members
        direct = reported(person, "social_security", period)
        if "tax_exempt_social_security" in sources and direct.any():
            components = [
                "social_security_dependents",
                "social_security_disability",
                "social_security_retirement",
                "social_security_survivors",
            ]
            difference = add(person, period, components) - person(
                "social_security", period
            )
            income = income + tax_unit.sum(where(direct, 0, difference))
        return income
