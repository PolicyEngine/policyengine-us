from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.ptc.aca_ptc_coverage_family_premium import (
    coverage_family_share,
)
from policyengine_us.variables.gov.aca.ptc.monthly_selected_marketplace_plan_premium_proxy import (
    modeled_selected_plan_premium,
)


def has_plan_premium_value(value):
    # Core's negative-zero default marks omitted rows. An explicit $0
    # premium has a positive sign and can indicate a gap in coverage.
    return ~((value == 0) & np.signbit(value))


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
        "selected-plan premium overrides one-twelfth of an annual plan quote. "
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
        monthly_name = "monthly_selected_marketplace_plan_premium_proxy"
        annual_name = "selected_marketplace_plan_premium_proxy"
        monthly = tax_unit(monthly_name, period)
        monthly_input = has_input_for_period(simulation, monthly_name, period)
        has_monthly = monthly_input & has_plan_premium_value(monthly)
        if has_input_for_period(simulation, annual_name, year):
            annual = tax_unit(annual_name, year)
            has_annual = has_plan_premium_value(annual)
            use_annual = has_annual & ~has_monthly
            monthly = where(use_annual, annual / MONTHS_IN_YEAR, monthly)
            has_quote = has_monthly | has_annual
        else:
            has_quote = has_monthly

        # A sparse monthly input replaces the proxy array. Recover the
        # modeled price for rows with neither a monthly nor an annual quote.
        missing_proxy = monthly_input & ~has_quote
        if missing_proxy.any():
            monthly = where(
                missing_proxy, modeled_selected_plan_premium(tax_unit, period), monthly
            )

        person = tax_unit.members
        member = person("is_aca_tax_family_member", year)
        if not member.all():
            enrolled = person("is_aca_marketplace_enrollee", year)
            shared = tax_unit.any(enrolled & ~member)
            if shared.any():
                share = coverage_family_share(
                    tax_unit, period, parameters, member, enrolled
                )
                monthly = monthly * where(shared, share, 1)

        benchmark = tax_unit("aca_ptc_slcsp", period)
        proxy = where(has_quote | (monthly > 0), max_(0, monthly), benchmark)
        return where(supplied >= 0, supplied, proxy)
