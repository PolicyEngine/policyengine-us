from policyengine_us.model_api import *


class il_scretd_deferral_amount(Variable):
    value_type = float
    entity = TaxUnit
    label = "Illinois Senior Citizens Real Estate Tax Deferral amount"
    documentation = (
        "The most that a new deferral can be in the year: the property taxes, up "
        "to the annual maximum and to 80% of the home equity of the head and "
        "spouse. The equity limit needs home_equity. An owner whose equity is "
        "exactly $0 can't be told apart from one who didn't enter it, so 0 "
        "leaves the limit out. Earlier deferrals, interest and lien fees also "
        "count towards the 80%, but have no input."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IL
    reference = (
        "https://www.ilga.gov/legislation/ilcs/documents/032000300K3.htm",
        "https://tax.illinois.gov/research/publications/pio-64.html",
    )

    def formula(tax_unit, period, parameters):
        # Note: This is a loan, not a benefit. The deferred amount accrues
        # interest (3% simple for 2023+, 6% prior) and must be repaid upon
        # sale, transfer, or death. Interest accumulation is not modeled.
        p = parameters(period).gov.states.il.idor.scretd
        eligible = tax_unit("il_scretd_eligible", period)
        real_estate_taxes = add(tax_unit, period, ["real_estate_taxes"])
        # 320 ILCS 30/2(g) and 30/3(1); IL-1017 Worksheet B.
        # The statutory ceiling includes earlier deferrals and interest.
        # We model the maximum new principal assuming no outstanding
        # deferral balance, accrued interest or lien fees.
        # home_equity is 0 when nobody enters it. As ny_mortgage_interest_deduction
        # does for the home's value, take 0 as unknown and apply no limit.
        home_equity = tax_unit_non_dep_add(tax_unit, period, ["home_equity"])
        equity_limit = where(
            home_equity == 0, np.inf, max_(home_equity, 0) * p.max_equity_share
        )
        capped_deferral = min_(
            min_(real_estate_taxes, p.max_annual_deferral), equity_limit
        )
        return where(eligible, capped_deferral, 0)
