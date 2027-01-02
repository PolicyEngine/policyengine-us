from policyengine_us.model_api import *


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
        "When no unit supplies an amount, set or_no_prior_year_tax to true "
        "to report zero for an individual tax unit. For units with a false "
        "or blank report, the model uses this year's "
        "or_income_tax_before_credits. Unlike the statutory kicker, this "
        "estimate changes with current-year income and deductions. After the "
        "kicker, a change in tax before credits counts at one minus the kicker "
        "rate (0.90137 in 2025 and 0.5572 in 2023). To compare households or "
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
        # The kicker on an odd-year return is a percentage of the prior year's
        # liability (2025 OR-40 line 32: 9.863% of 2024 liability). Household
        # and microsimulation inputs usually cover a single year, so reading
        # period.last_year would return 0; the current-year liability is used
        # as a proxy instead. An explicit input overrides this formula.
        no_prior_tax = tax_unit("or_no_prior_year_tax", period)
        return where(no_prior_tax, 0, tax_unit("or_income_tax_before_credits", period))
