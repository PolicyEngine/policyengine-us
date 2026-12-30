"""Retain Maine's individual annual fallback when Core builds sparse monthly arrays."""

from policyengine_core import periods


ASSET_INPUTS = ("bank_account_assets", "stock_assets", "bond_assets")


def _values(raw, default_period):
    if isinstance(raw, dict):
        return raw
    return {str(default_period): raw} if raw is not None and default_period else {}


def _annual_value(values, year):
    return values.get(
        str(year), values.get(year, values.get(periods.period(str(year))))
    )


def _in_maine(household, year, default_period):
    for name in ("state_code_str", "state_code", "state_name", "state_fips"):
        raw = household.get(name)
        if isinstance(raw, dict):
            state = _annual_value(raw, year)
        elif (
            raw is not None
            and default_period
            and periods.period(str(default_period)).start.year == year
        ):
            state = raw
        else:
            continue
        if state is not None:
            if name == "state_fips":
                return str(state) == "23"
            return getattr(state, "name", state) in ("ME", "Maine")
    return False


def complete_me_msp_asset_observations(situation, default_period, parameters):
    people = situation.get("people", {})
    households = situation.get("households", {})
    if not isinstance(people, dict) or not isinstance(households, dict):
        return

    # A zero reported for a month is an observation, even if the person also
    # supplies aggregate SSI resources. Preserve presence before Core fills sparse
    # rows. A zero for the whole year leaves open whether the rest of the aggregate
    # is liquid, unless the person enters all three balances.
    for person in people.values():
        if not isinstance(person, dict) or "ssi_countable_resources" not in person:
            continue
        balances = [
            {
                str(date): value
                for date, value in _values(person.get(name), default_period).items()
                if value is not None
            }
            for name in ASSET_INPUTS
        ]
        supplied = {
            date: True
            for entries in balances
            for date, value in entries.items()
            if value != 0 or len(date) > 4 or all(date in other for other in balances)
        }
        if supplied:
            person["me_msp_liquid_asset_component_reported"] = supplied

    if len(people) < 2:
        return

    # An observation from any person creates a population-wide array. Core
    # otherwise initializes people absent from that month's array to zero.
    # Restore the per-person defaults only during Maine's resource test.
    for name in ASSET_INPUTS:
        observed = {}
        for member, person in people.items():
            if not isinstance(person, dict):
                continue
            for date in _values(person.get(name), default_period):
                if not date or len(str(date)) <= 4:
                    continue
                try:
                    period = periods.period(str(date))
                except (ValueError, TypeError):
                    continue
                if period.unit == periods.MONTH and period.size == 1:
                    observed.setdefault(period, set()).add(member)
        for month, reported_members in observed.items():
            year = month.start.year
            if not parameters(
                month
            ).gov.states.me.dhhs.msp.liquid_asset_limit.individual:
                continue
            for household in households.values():
                if not isinstance(household, dict) or not _in_maine(
                    household, year, default_period
                ):
                    continue
                for member in household.get("members", ()):
                    if member in reported_members:
                        continue
                    person = people.get(member)
                    if not isinstance(person, dict):
                        continue
                    values = _values(person.get(name), default_period)
                    balance = _annual_value(values, year)
                    if balance is not None:
                        person[name] = {**values, str(month): balance}
