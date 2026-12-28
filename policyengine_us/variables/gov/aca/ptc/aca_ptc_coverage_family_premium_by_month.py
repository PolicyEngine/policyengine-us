from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_share,
)
from policyengine_us.variables.gov.aca.ptc.monthly_selected_marketplace_plan_premium_proxy import (
    unconditional_monthly_selected_marketplace_plan_premium,
)
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    in_ptc_coverage_family,
)


class aca_ptc_coverage_family_premium_by_month(Variable):
    value_type = float
    entity = TaxUnit
    label = "Marketplace premium for the coverage family by month"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-26/section-1.36B-3#p-1.36B-3(d)(1)(i)"
    )
    documentation = (
        "The enrolled premium for the coverage family. Supply the family's "
        "premium directly when policies are priced separately. A monthly "
        "selected-plan premium overrides the monthly part of an annual plan "
        "quote. An annual premium pays for the months outside reported family "
        "Medicaid. A supplied aca_ptc_coverage_family_premium above zero is "
        "the family's premium for the year. "
        "Allocate a modeled shared policy using the families' benchmarks. "
        "When the model has no plan price, use the coverage-family benchmark."
    )

    def formula(tax_unit, period, parameters):
        family_premium = "monthly_enrolled_coverage_family_premium"
        simulation = tax_unit.simulation
        supplied = tax_unit.filled_array(-1.0)
        if has_input_for_period(simulation, family_premium, period):
            supplied = tax_unit(family_premium, period)
            if (supplied >= 0).all():
                return supplied

        year = period.this_year
        share = tax_unit("marketplace_share_of_year_outside_family_medicaid", year)
        marketplace_months = max_(1, MONTHS_IN_YEAR * share)
        annual_family_premium = "aca_ptc_coverage_family_premium"
        if has_input_for_period(simulation, annual_family_premium, year):
            # Zero can also be a tax unit that left the premium out.
            annual = tax_unit(annual_family_premium, year)
            supplied = where(
                (supplied < 0) & (annual > 0), annual / marketplace_months, supplied
            )
        monthly_name = "monthly_selected_marketplace_plan_premium_proxy"
        annual_name = "selected_marketplace_plan_premium_proxy"
        monthly = tax_unit.filled_array(-1.0)
        if has_input_for_period(simulation, monthly_name, period):
            monthly = tax_unit(monthly_name, period)
        has_monthly = monthly >= 0
        if has_input_for_period(simulation, annual_name, year):
            annual = tax_unit(annual_name, year)
            has_annual = annual >= 0
            use_annual = has_annual & ~has_monthly
            monthly = where(use_annual, annual / marketplace_months, monthly)
            has_quote = has_monthly | has_annual
        else:
            has_quote = has_monthly

        # Pricing feeds effective take-up, so do not ask for enrollment here.
        person = tax_unit.members
        if not has_quote.all():
            pays = tax_unit.any(person("pays_aca_premium", year))
            modeled = unconditional_monthly_selected_marketplace_plan_premium(
                tax_unit, period
            )
            monthly = where(has_quote, monthly, where(pays, modeled, 0))

        member = in_ptc_coverage_family(person, year)
        if not member.all():
            enrolled = person("is_aca_marketplace_enrollee", year)
            shared = tax_unit.any(enrolled & ~member)
            if shared.any():
                share = coverage_family_share(
                    tax_unit, period, parameters, member, enrolled, monthly_quote=True
                )
                monthly = monthly * where(shared, share, 1)

        benchmark = tax_unit("aca_ptc_slcsp", period)
        proxy = where(has_quote | (monthly > 0), max_(0, monthly), benchmark)
        return where(supplied >= 0, supplied, proxy)
