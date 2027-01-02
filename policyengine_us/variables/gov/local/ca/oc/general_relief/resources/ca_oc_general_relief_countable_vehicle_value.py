from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states._newest_entry import newest_entry


def latest_year(population, name, period):
    """Date each home's own balance, including an explicit zero."""
    simulation = population.simulation
    periods = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    year = np.zeros(population.count, dtype=int)
    for entry in sorted(periods):
        if entry.start <= period.start:
            year = where(reported(population, name, entry), entry.start.year, year)
    return year


class ca_oc_general_relief_countable_vehicle_value(Variable):
    value_type = float
    entity = SPMUnit
    label = "Orange County General Relief countable vehicle value"
    unit = USD
    quantity_type = STOCK
    definition_period = YEAR
    defined_for = "in_oc"
    reference = "https://www.ssa.ocgov.com/sites/ssa/files/2023-04/GR%20Reg%20SECTION%2060%20-%20Approved%20-%20March%202023_0.pdf#page=2"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.local.ca.oc.general_relief.resources
        home = spm_unit.household.reference_entity

        def balance(name):
            amount = home.project(newest_entry(home, name, period))
            return round_to_cents(spm_unit.value_from_first_person(amount))

        reported_equity = balance("household_vehicles_equity")
        gross_value = balance("household_vehicles_value")
        net_value = gross_value - balance("household_vehicles_debt")

        def home_year(name):
            years = home.project(latest_year(home, name, period))
            return spm_unit.value_from_first_person(years)

        # Section 60.4.c tests net value. Without a current loan, even
        # zero or negative net equity is an answer when this home entered it.
        value_year = home_year("household_vehicles_value")
        equity_year = home_year("household_vehicles_equity")
        current_year = period.start.year
        debt_year = home_year("household_vehicles_debt")
        has_loan = debt_year == current_year
        use_equity = ((reported_equity > 0) & (equity_year >= value_year)) | (
            (equity_year == current_year) & ~has_loan
        )
        equity = round_to_cents(max_(where(use_equity, reported_equity, net_value), 0))
        exempt_equity = round_to_cents(
            newest_entry(spm_unit, "ca_oc_general_relief_exempt_vehicle_equity", period)
        )
        # One vehicle worth no more than the limit is excluded, and one worth
        # more counts in full. Use the aggregate as a proxy for one vehicle
        # when individual vehicle values are unavailable.
        exempt_year = latest_year(
            spm_unit, "ca_oc_general_relief_exempt_vehicle_equity", period
        )
        vehicles = spm_unit.value_from_first_person(
            home.project(newest_entry(home, "household_vehicles_owned", period))
        )
        one_vehicle = vehicles == 1
        has_count = home_year("household_vehicles_owned") == current_year
        # Only -1 denotes an unknown exemption. Other negative entries
        # cannot qualify a car or reinstate an older balance.
        has_exemption = (exempt_year == current_year) & (exempt_equity != -1)
        current_single = one_vehicle & has_count & has_exemption

        def incomplete_report():
            # Without a loan, one car's exemption cannot establish a fleet's
            # equity. A zero exemption gives no balance even for one car.
            return (
                (gross_value > 0)
                & (value_year > equity_year)
                & (
                    (~has_loan & (~current_single | (exempt_equity == 0)))
                    # Without a count, an exclusion from an earlier year
                    # belongs to the earlier equity. Keep both.
                    | (
                        ((vehicles > 1) | (~one_vehicle & (exempt_equity >= 0)))
                        & ~has_exemption
                    )
                )
            )

        incomplete = incomplete_report()
        equity = where(incomplete & (reported_equity > 0), reported_equity, equity)
        # For one car, a qualifying current exemption identifies its net
        # value unless the home supplied equity or a current loan (even zero).
        infer_equity = (
            current_single
            & ~use_equity
            & ~has_loan
            & (exempt_equity > 0)
            & (exempt_equity < gross_value)
            & (exempt_equity <= p.vehicle_exclusion)
        )
        equity = where(infer_equity, exempt_equity, equity)
        newer = where(use_equity, equity_year, value_year) > exempt_year
        keep_exemption = (exempt_equity >= 0) & (
            ~(one_vehicle & newer)
            # A loan older than the price cannot show that a car above
            # the limit now qualifies. Keep the earlier zero exclusion.
            | (
                incomplete
                & (
                    (exempt_equity > 0)
                    | (reported_equity > 0)
                    | ((gross_value > p.vehicle_exclusion) & (debt_year < value_year))
                )
            )
        )
        exempt_equity = where(keep_exemption, exempt_equity, equity)
        exemption = where(
            exempt_equity <= p.vehicle_exclusion, min_(exempt_equity, equity), 0
        )
        return round_to_cents(equity - exemption)
