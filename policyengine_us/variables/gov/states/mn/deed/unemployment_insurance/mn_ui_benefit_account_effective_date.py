from policyengine_us.model_api import *


class mn_ui_benefit_account_effective_date(Variable):
    """Effective date of the benefit account as an integer YYYYMMDD. Supply
    the account's official effective date, including for accounts beginning
    on or after the October rate change. Zero uses the annual period's
    January rates and the standard benefit year length. The weekly benefit
    caps start on October 27, 2024, and the qualifying-wage threshold on
    October 26, 2025. An account effective before October 26, 2025 has no
    threshold, so it fails monetary eligibility and receives $0.
    PolicyEngine cannot derive the effective date from annual data, so this
    is a direct input.
    """

    value_type = int
    entity = Person
    label = "Minnesota UI benefit account effective date (YYYYMMDD)"
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/268.07",
        "https://www.revisor.mn.gov/statutes/2026/cite/268.035",
    )


def benefit_account_amounts(person, period, parameters, group, *names, missing=None):
    """Read indexed dollar amounts on each claimant's account effective date.

    A date before an amount's first value raises an error, unless `missing`
    gives the value to use instead.
    """
    dates = person("mn_ui_benefit_account_effective_date", period)
    amounts = [np.empty(dates.shape) for name in names]
    for account_date in np.unique(dates):
        if account_date == 0:
            effective_instant = period.start
        else:
            year, month_day = divmod(int(account_date), 10_000)
            month, day = divmod(month_day, 100)
            effective_instant = f"{year:04d}-{month:02d}-{day:02d}"
        p = parameters(effective_instant).gov.states.mn.deed.unemployment_insurance
        group_parameters = getattr(p, group)
        mask = dates == account_date
        for name, amount in zip(names, amounts):
            if missing is None:
                amount[mask] = getattr(group_parameters, name)
            else:
                amount[mask] = getattr(group_parameters, name, missing)
    return amounts
