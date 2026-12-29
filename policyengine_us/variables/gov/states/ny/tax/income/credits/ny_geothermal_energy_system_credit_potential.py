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
        qualified_expenditures = max_(
            tax_unit("ny_qualified_geothermal_energy_system_expenditures", period), 0
        )
        carryover = max_(
            tax_unit("ny_geothermal_energy_system_credit_carryover", period), 0
        )
        if not qualified_expenditures.any():
            return carryover

        p = parameters(period).gov.states.ny.tax.income.credits.geothermal_energy_system
        raw_service_date = tax_unit("ny_geothermal_energy_system_service_date", period)
        has_service_date = raw_service_date != np.datetime64(date.min)
        # Section 606(g-4)(8) restricts eligibility to systems placed in service
        # from 2022 onward and no later than the tax year being claimed.
        valid_service_date = (~has_service_date) | (
            (raw_service_date >= np.datetime64("2022-01-01"))
            & (raw_service_date <= np.datetime64(period.stop.date))
        )

        cap = p.cap
        # Section 606(g-4)(1) sets the cap by the equipment's service date.
        cap_increase = instant("2025-07-01")
        total_lease_payments = max_(
            tax_unit("ny_qualified_geothermal_lease_total_payments", period), 0
        )
        has_lease = total_lease_payments > 0
        years_elapsed = tax_unit("ny_geothermal_lease_years_elapsed", period)
        if period.start.year >= cap_increase.year:
            service_date = where(
                has_service_date,
                raw_service_date,
                np.datetime64(period.start.date),
            )
            before_increase = parameters(
                min(period.start, cap_increase.offset(-1, DAY))
            ).gov.states.ny.tax.income.credits.geothermal_energy_system.cap
            after_increase = parameters(
                max(period.start, cap_increase)
            ).gov.states.ny.tax.income.credits.geothermal_energy_system.cap
            inferred_pre_increase_lease = (
                (~has_service_date)
                & has_lease
                & (years_elapsed > 0)
                & ((period.start.year - years_elapsed) < cap_increase.year)
            )
            cap = where(
                (service_date < np.datetime64(cap_increase.date))
                | inferred_pre_increase_lease,
                before_increase,
                after_increase,
            )

        current_credit = min_(qualified_expenditures * p.rate, cap)
        if has_lease.any():
            prior_lease_credit = max_(
                tax_unit("ny_geothermal_lease_credit_prior_years", period), 0
            )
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

        current_credit = where(valid_service_date, current_credit, 0)
        return current_credit + carryover
