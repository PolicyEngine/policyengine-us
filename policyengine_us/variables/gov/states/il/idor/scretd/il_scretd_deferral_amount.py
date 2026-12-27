from policyengine_us.model_api import *


class il_scretd_deferral_amount(Variable):
    value_type = float
    entity = TaxUnit
    label = "Illinois Senior Citizens Real Estate Tax Deferral amount"
    documentation = (
        "The deferral cannot exceed the property taxes or the annual maximum. "
        "The 80% equity limit applies when the head, any spouse and any older "
        "dependent each enter their share of home equity. Zero counts as an entry. Earlier deferrals, "
        "interest and lien fees also count toward the limit but have no input."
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
        person = tax_unit.members
        # An older dependent can own the home and be the one who asks for the deferral.
        filer = ~person("is_tax_unit_dependent", period) | person(
            "il_scretd_age_eligible", period
        )
        equity = person("home_equity", period)
        # Check for negative zero before adding. A loss or an entered zero counts.
        missing = (equity == 0) & np.signbit(equity)
        complete = (
            has_input_for_period(tax_unit.simulation, "home_equity", period)
            & tax_unit.any(filer)
            & ~tax_unit.any(filer & missing)
        )
        # Round each share to cents before adding the shares.
        share_cents = np.rint(equity.astype(np.float64) * 100)
        equity_cents = tax_unit.sum(where(filer, share_cents, 0))
        limit_cents = np.rint(max_(equity_cents, 0) * p.max_equity_share)
        base = min_(real_estate_taxes, p.max_annual_deferral)
        base_cents = np.rint(base.astype(np.float64) * 100)
        capped_deferral = where(
            complete & (limit_cents < base_cents), limit_cents / 100, base
        )
        return where(eligible, capped_deferral, 0)
