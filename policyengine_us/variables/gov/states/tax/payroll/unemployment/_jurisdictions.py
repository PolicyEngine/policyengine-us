from policyengine_us.model_api import *


STATE_UNEMPLOYMENT_TAX_JURISDICTIONS = (
    ("states", "AL", "al"),
    ("states", "AK", "ak"),
    ("states", "AZ", "az"),
    ("states", "AR", "ar"),
    ("states", "CA", "ca"),
    ("states", "CO", "co"),
    ("states", "CT", "ct"),
    ("states", "DE", "de"),
    ("states", "DC", "dc"),
    ("states", "FL", "fl"),
    ("states", "GA", "ga"),
    ("states", "HI", "hi"),
    ("states", "ID", "id"),
    ("states", "IL", "il"),
    ("states", "IN", "in"),
    ("states", "IA", "ia"),
    ("states", "KS", "ks"),
    ("states", "KY", "ky"),
    ("states", "LA", "la"),
    ("states", "ME", "me"),
    ("states", "MD", "md"),
    ("states", "MA", "ma"),
    ("states", "MI", "mi"),
    ("states", "MN", "mn"),
    ("states", "MS", "ms"),
    ("states", "MO", "mo"),
    ("states", "MT", "mt"),
    ("states", "NE", "ne"),
    ("states", "NV", "nv"),
    ("states", "NH", "nh"),
    ("states", "NJ", "nj"),
    ("states", "NM", "nm"),
    ("states", "NY", "ny"),
    ("states", "NC", "nc"),
    ("states", "ND", "nd"),
    ("states", "OH", "oh"),
    ("states", "OK", "ok"),
    ("states", "OR", "or"),
    ("states", "PA", "pa"),
    ("states", "RI", "ri"),
    ("states", "SC", "sc"),
    ("states", "SD", "sd"),
    ("states", "TN", "tn"),
    ("states", "TX", "tx"),
    ("states", "UT", "ut"),
    ("states", "VT", "vt"),
    ("states", "VA", "va"),
    ("states", "WA", "wa"),
    ("states", "WV", "wv"),
    ("states", "WI", "wi"),
    ("states", "WY", "wy"),
    ("territories", "PR", "pr"),
    ("territories", "VI", "vi"),
)

STATE_EMPLOYER_UNEMPLOYMENT_TAX_VARIABLES = tuple(
    f"{slug}_employer_state_unemployment_tax"
    for _, _, slug in STATE_UNEMPLOYMENT_TAX_JURISDICTIONS
)


MONTHS_IN_QUARTER = 3


def _jurisdiction_parameter_values(
    parameters, instant, parameter_name: str, jurisdictions
) -> list:
    gov = parameters(instant).gov
    return [
        getattr(
            getattr(getattr(gov, group), slug).tax.payroll.unemployment,
            parameter_name,
        )
        for group, _, slug in jurisdictions
    ]


def select_state_unemployment_tax_parameter(
    person: Population,
    period: Period,
    parameters,
    parameter_name: str,
    quarterly: bool = False,
) -> ArrayLike:
    """Read unemployment parameters only for jurisdictions in the simulation."""
    state_code = person.household("state_code_str", period)
    jurisdictions = []
    conditions = []
    for jurisdiction in STATE_UNEMPLOYMENT_TAX_JURISDICTIONS:
        in_jurisdiction = state_code == jurisdiction[1]
        if in_jurisdiction.any():
            jurisdictions.append(jurisdiction)
            conditions.append(in_jurisdiction)

    if quarterly:
        instants = period.get_subperiods(MONTH)[::MONTHS_IN_QUARTER]
        if not jurisdictions:
            return np.zeros((len(instants), len(state_code)))
        return np.stack(
            [
                select(
                    conditions,
                    _jurisdiction_parameter_values(
                        parameters, instant, parameter_name, jurisdictions
                    ),
                    default=0,
                )
                for instant in instants
            ]
        )

    if not jurisdictions:
        return np.zeros(len(state_code))
    values = _jurisdiction_parameter_values(
        parameters, period, parameter_name, jurisdictions
    )
    return select(conditions, values, default=0)


def quarterly_state_unemployment_tax_rates(person, period, parameters):
    rates = select_state_unemployment_tax_parameter(
        person, period, parameters, "default_rate", quarterly=True
    )
    in_georgia = person.household("state_code_str", period) == "GA"
    if in_georgia.any():
        # The rate at initial coverage applies to the employer's wages for the year.
        months = period.get_subperiods(MONTH)
        coverage_month = person("ga_unemployment_employer_first_covered_month", period)
        month_index = np.clip(coverage_month[in_georgia], 1, len(months)) - 1
        georgia_rates = np.array(
            [
                parameters(month).gov.states.ga.tax.payroll.unemployment.default_rate
                for month in months
            ]
        )
        rates[:, in_georgia] = georgia_rates[month_index]
    return rates


def taxable_wage_weighted_unemployment_tax_rate(rates, gross_wages, taxable_wages):
    """Spread gross wages evenly and use the annual taxable balance in order."""
    quarterly_wages = np.maximum(gross_wages, taxable_wages) / len(rates)
    quarters_elapsed = np.arange(len(rates))[:, np.newaxis]
    taxable_by_quarter = np.clip(
        taxable_wages - quarters_elapsed * quarterly_wages, 0, quarterly_wages
    )
    tax = (rates * taxable_by_quarter).sum(axis=0)
    return np.divide(
        tax, taxable_wages, out=rates.mean(axis=0), where=taxable_wages > 0
    )
