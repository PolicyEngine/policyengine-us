from policyengine_us.model_api import *
from policyengine_us.tools.social_security_benefit_levers import (
    benefit_with_levers,
    government_pension_offsets,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_income import (
    _INCOME_PARTS,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_receives_ssi,
    il_tanf_ssi_hidden_by_entry,
    il_tanf_ssi_unknown,
)

# Don't restore disability benefits. PM 08-01-07-c exempts a parent's own
# benefit up to the SSI payment level, but this formula counts it in full.
_BENEFIT_KINDS = [
    "social_security_dependents",
    "social_security_retirement",
    "social_security_survivors",
]
# Keep additive totals in sync with their adds lists. For calculated totals,
# _own_amount applies the benefit rules when another person enters a total.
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
# SSI counts disability benefits in full (20 CFR 416.1121(a)).
_SSI_PARTS = {
    **_PARTS,
    "social_security": [*_BENEFIT_KINDS, "social_security_disability"],
    "social_security_disability": ["social_security_disability_reported"],
}


def _own_amount(person, name, year, all_parts=_PARTS):
    """What the total gives a person when nobody enters it."""
    if name == "total_unemployment_compensation":
        entered = person("unemployment_compensation", year)
        modeled = person("modeled_state_unemployment_compensation", year)
        return where(entered != 0, entered, modeled)
    if name in ("social_security_dependents", "social_security_survivors"):
        component = name.removeprefix("social_security_")
        spouse, survivor = government_pension_offsets(person, year)
        offset = spouse if component == "dependents" else survivor
        return max_(benefit_with_levers(person, year, component) - offset, 0)
    return add(person, year, all_parts[name])


def _hidden_amount(person, name, year, all_parts=_PARTS):
    """What other people's entries of a total hide from a person's own amount.

    Once somebody enters a total, everyone without an entry of it reads zero
    (policyengine-core#810). Their own parts are then missing.
    """
    parts = all_parts.get(name, [])
    missing = sum(_hidden_amount(person, part, year, all_parts) for part in parts)
    entries = entered_values(person, name, year) if parts else None
    blank = np.array([entry is None for entry in entries or [None]])
    if np.all(blank):
        return missing
    return where(blank, _own_amount(person, name, year, all_parts) + missing, 0)


class il_tanf_hidden_ssi_countable_income(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "SSI countable income hidden by another person's entered total for Illinois TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = "https://www.law.cornell.edu/uscode/text/42/1382a#b"

    def formula(person, period, parameters):
        sources = parameters(period).gov.ssa.ssi.income.sources.unearned
        hidden = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            hidden += _hidden_amount(person, source, period.this_year, _SSI_PARTS)
        if not np.any(hidden):
            return hidden
        # 20 CFR 416.1802(b)(1) counts an eligible couple's combined income.
        couple = person("ssi_couple_computation_applies", period)
        spouse = np.maximum(_ssi_spouse_index(person, period.this_year), 0)
        hidden = hidden + where(couple, hidden[spouse], 0)

        # Apply SSI exclusions once to the combined income. Only the change
        # in countable income reduces the calculated payment.
        visible = person("ssi_marital_unearned_income", period)
        return ssi_countable_income(
            person,
            period,
            parameters,
            unearned_income=visible + hidden / MONTHS_IN_YEAR,
        ) - ssi_countable_income(person, period, parameters)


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
        receives_ssi = il_tanf_receives_ssi(person, period)
        hidden_ssi = il_tanf_ssi_hidden_by_entry(person, period, receives_ssi)
        # Add nothing back in a unit whose SSI can't be worked out.
        known = ~(receives_ssi | il_tanf_ssi_unknown(person, period))
        total = 0
        for source in sources:
            hidden = _hidden_amount(person, source, period.this_year) * known
            amount = person(source, period) + hidden / MONTHS_IN_YEAR
            total = total + max_(amount, 0)
        return total * ~hidden_ssi
