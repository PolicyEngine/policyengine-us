from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_income import (
    _INCOME_PARTS,
)

_BENEFIT_KINDS = [
    "social_security_dependents",
    "social_security_disability",
    "social_security_retirement",
    "social_security_survivors",
]
# Keep these parts in sync with each variable's adds list.
_PARTS = {
    **_INCOME_PARTS,
    "social_security": _BENEFIT_KINDS,
    **{kind: [f"{kind}_reported"] for kind in _BENEFIT_KINDS},
    "total_unemployment_compensation": ["unemployment_compensation"],
    "military_retirement_income": [
        "military_retirement_pay",
        "military_retirement_pay_survivors",
    ],
    "retirement_distributions": [
        "taxable_retirement_distributions",
        "tax_exempt_retirement_distributions",
    ],
    "taxable_retirement_distributions": [
        "taxable_ira_distributions",
        "taxable_401k_distributions",
        "taxable_sep_distributions",
        "taxable_403b_distributions",
        "keogh_distributions",
    ],
    "tax_exempt_retirement_distributions": [
        "tax_exempt_ira_distributions",
        "tax_exempt_401k_distributions",
        "tax_exempt_sep_distributions",
        "tax_exempt_403b_distributions",
    ],
}


def _hidden_amount(person, name, year):
    """What other people's entries of a total hide from a person's own amount.

    Once somebody enters a total, everyone without an entry of it reads zero
    (policyengine-core#810). Their own parts are then missing.
    """
    parts = _PARTS.get(name, [])
    missing = sum(_hidden_amount(person, part, year) for part in parts)
    entries = entered_values(person, name, year) if parts else None
    blank = np.array([entry is None for entry in entries or [None]])
    if np.all(blank):
        return missing
    return where(blank, add(person, year, parts) + missing, 0)


class il_tanf_gross_unearned_income(Variable):
    value_type = float
    entity = Person
    label = (
        "Illinois Temporary Assistance for Needy Families (TANF) gross unearned income"
    )
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=15259",  # PM 08-01-07
        "https://www.dhs.state.il.us/page.aspx?item=15196",  # WAG 08-01-01-b
    )

    def formula(person, period, parameters):
        # PM 08-01-07 budgets gross unearned income, so a negative source can't
        # cancel another source or anyone else's income. WAG 08-01-01-b on farm rent:
        # "There is no income available for the month expenses exceed gross rental
        # income."
        sources = parameters(period).gov.states.il.dhs.tanf.income.sources.unearned
        total = 0
        for source in sources:
            hidden = _hidden_amount(person, source, period.this_year)
            amount = person(source, period) + hidden / MONTHS_IN_YEAR
            total = total + max_(amount, 0)
        return total
