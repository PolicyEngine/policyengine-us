from importlib import import_module

from policyengine_us.model_api import *


# The state package name "or" is a Python keyword.
oregon_tax_from_income = import_module(
    "policyengine_us.variables.gov.states.or.tax.income.or_income_tax_before_credits"
).oregon_tax_from_income


class or_tax_before_credits_in_prior_year(Variable):
    value_type = float
    entity = TaxUnit
    label = "OR tax before credits in prior year"
    unit = USD
    documentation = (
        "Oregon's kicker is a percentage of the preceding tax year's Oregon "
        "tax liability (ORS 291.349(5)(c)). Enter that liability after the "
        "credit for tax paid to another state (ORS 316.082) and the credits "
        "under ORS 316.131 and 316.292, before all other credits (ORS "
        "291.349(5)(e)). Enter 0 if the filer owed no Oregon tax for that "
        "year or did not file an Oregon return for it. If you enter a value "
        "for any tax unit, enter one for every tax unit in the simulation. "
        "Omitted units then get zero.\n\n"
        "When no unit supplies a value, the model uses this year's "
        "Oregon tax before credits, computed without subtractions unavailable "
        "on last year’s return (in 2025, tips, overtime pay and vehicle loan "
        "interest). The estimate still varies with current income and other "
        "deductions. To compare households or "
        "policies or calculate a marginal tax rate in a kicker year, enter "
        "the same fixed amount in both cases, such as the baseline liability."
    )
    definition_period = YEAR
    reference = (
        "https://www.oregonlegislature.gov/bills_laws/ors/ors291.html",  # ORS 291.349(5)
        # PDF pages 18, 20 (Table 8 and kicker worksheet)
        "https://www.oregon.gov/dor/forms/FormsPubs/form-or-40-inst_101-040-1_2025.pdf#page=18",
    )
    defined_for = StateCode.OR

    def formula(tax_unit, period, parameters):
        # 2025 OR-40 line 32 uses 9.863% of 2024 liability. Single-year
        # inputs usually lack last year's income. An entered tax overrides
        # this estimate, including when the filer enters zero.
        income = parameters(period).gov.states["or"].tax.income
        excluded = income.credits.kicker.excluded_subtractions
        current_tax = tax_unit("or_income_tax_before_credits", period)
        if not excluded:
            return current_tax

        retained = [
            name for name in income.subtractions.subtractions if name not in excluded
        ]
        retained_total = max_(0, add(tax_unit, period, retained))
        add_back = tax_unit("or_income_subtractions", period) - retained_total
        # Restore the difference before applying the taxable income floor.
        agi = tax_unit("or_agi", period) + add_back
        taxable = max_(0, agi - tax_unit("or_deductions", period))
        filing_status = tax_unit("filing_status", period)
        estimate = oregon_tax_from_income(taxable, filing_status, income.rates)
        return where(add(tax_unit, period, excluded) > 0, estimate, current_tax)
