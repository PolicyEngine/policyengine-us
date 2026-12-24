from policyengine_us.model_api import *


class mn_ui_benefit_account_effective_date(Variable):
    """Effective date of the benefit account as an integer YYYYMMDD. Supply
    the account's official effective date, including for accounts beginning
    on or after the October rate change. Zero uses the annual period's
    January rates and the standard benefit year length. The weekly benefit
    caps and the qualifying-wage threshold start on October 27, 2024.
    PolicyEngine carries each parameter's first value back to January 1,
    2015, so an account effective from January 1, 2015 through October 26,
    2024 uses the October 27, 2024 amounts and has a benefit year that ends
    before 2026. Earlier dates are outside model coverage.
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


def benefit_account_amounts(person, period, parameters, group, *names):
    """Read indexed dollar amounts on each claimant's account effective date."""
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
            amount[mask] = getattr(group_parameters, name)
    return amounts
