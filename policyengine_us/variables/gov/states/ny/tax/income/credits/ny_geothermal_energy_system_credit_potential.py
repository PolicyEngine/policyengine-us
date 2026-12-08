from policyengine_us.model_api import *
from policyengine_core.periods import instant


class ny_geothermal_energy_system_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York geothermal energy system credit available"
    documentation = "The current-year geothermal credit plus any unexpired carryover, before applying it against tax or electing a refund."
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # § 606(g-4)
    defined_for = StateCode.NY

    def formula_2022(tax_unit, period, parameters):
        qualified_expenditures = tax_unit(
            "ny_qualified_geothermal_energy_system_expenditures", period
        )
        carryover = tax_unit("ny_geothermal_energy_system_credit_carryover", period)
        if not qualified_expenditures.any():
            return carryover

        p = parameters(period).gov.states.ny.tax.income.credits.geothermal_energy_system
        cap = p.cap

        # Section 606(g-4)(1) sets the cap by the equipment's service date.
        cap_increase = instant("2025-07-01")
        if period.start.year >= cap_increase.year:
            service_date = tax_unit("ny_geothermal_energy_system_service_date", period)
            service_date = where(
                service_date == np.datetime64(date.min),
                np.datetime64(period.start.date),
                service_date,
            )
            before_increase = parameters(
                min(period.start, cap_increase.offset(-1, DAY))
            ).gov.states.ny.tax.income.credits.geothermal_energy_system.cap
            after_increase = parameters(
                max(period.start, cap_increase)
            ).gov.states.ny.tax.income.credits.geothermal_energy_system.cap
            cap = where(
                service_date < np.datetime64(cap_increase.date),
                before_increase,
                after_increase,
            )

        current_credit = min_(qualified_expenditures * p.rate, cap)
        total_lease_payments = tax_unit(
            "ny_qualified_geothermal_lease_total_payments", period
        )
        has_lease = total_lease_payments > 0
        if has_lease.any():
            prior_lease_credit = tax_unit(
                "ny_geothermal_lease_credit_prior_years", period
            )
            years_elapsed = tax_unit("ny_geothermal_lease_years_elapsed", period)
            # Section 606(g-4)(2)(D) applies the rate to the full contract.
            remaining_credit = max_(
                min_(total_lease_payments * p.rate, cap) - prior_lease_credit, 0
            )
            lease_credit = where(
                (years_elapsed >= 0) & (years_elapsed < p.lease_credit_year_limit),
                min_(qualified_expenditures, remaining_credit),
                0,
            )
            current_credit = where(has_lease, lease_credit, current_credit)

        return current_credit + carryover
