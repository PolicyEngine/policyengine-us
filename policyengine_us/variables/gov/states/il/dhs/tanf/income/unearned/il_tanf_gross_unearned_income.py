from datetime import date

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
    reported,
)
from policyengine_us.variables.gov.states.il.dhs.ccap.il_ccap_countable_income import (
    _INCOME_PARTS,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_adult_in_filing_unit import (
    il_tanf_shared_child_dependent,
)
from policyengine_us.variables.gov.states.il.dhs.tanf.assistance_unit.il_tanf_payment_eligible_requirements import (
    il_tanf_receives_ssi,
)

# Don't restore disability benefits. Under PM 08-01-07-c a parent's own
# benefit is exempt or takes the parent out of the case.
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
    "ssi_rental_income": ["rental_income"],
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
    amount = add(person, year, all_parts[name])
    return max_(amount, 0) if name == "ssi_rental_income" else amount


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


def il_tanf_hidden_disability(person, year):
    """The disability benefit that another person's entry of a total hides."""
    name = "social_security"
    every_kind = _hidden_amount(person, name, year, _SSI_PARTS)
    return np.zeros(person.count) + every_kind - _hidden_amount(person, name, year)


def _step_hidden(person, name, when):
    """Whether a step of SSI reads zero here because only other units enter it."""
    if not has_input_for_period(person.simulation, name, when):
        return np.zeros(person.count, dtype=bool)
    return ~person.spm_unit.any(reported(person, name, when))


def _ssi_reduction(person, period, parameters):
    """Calculated SSI lost to income or savings that other people's entries hide."""
    year = period.this_year
    p = parameters(period).gov.ssa.ssi
    sources = p.income.sources.unearned
    hidden = np.zeros(person.count, dtype=np.float64)
    for source in sources:
        hidden += _hidden_amount(person, source, year, _SSI_PARTS)
    # If SSI's own total is hidden, the visible sources are missing too.
    no_total = _step_hidden(person, "ssi_unearned_income", year)
    no_total |= _step_hidden(person, "ssi_marital_unearned_income", period)
    hidden += no_total * add(person, year, sources)
    # If countable income is hidden, the payment leaves out every income.
    no_income = _step_hidden(person, "ssi_countable_income", year)
    no_income |= _step_hidden(person, "ssi_countable_income_monthly", period)
    no_savings = _step_hidden(person, "ssi_countable_resources", year)
    if not (np.any(hidden) or np.any(no_income) or np.any(no_savings)):
        return hidden

    # 20 CFR 416.1802(b)(1) counts an eligible couple's combined income.
    couple = person("ssi_couple_computation_applies", period)
    spouse = _ssi_spouse_index(person, period)
    partner = np.maximum(spouse, 0)
    hidden = hidden + where(couple, hidden[partner], 0)

    # Apply SSI exclusions once to the combined income. Only the change
    # in countable income reduces the calculated payment.
    visible = person("ssi_marital_unearned_income", period)
    counted = ssi_countable_income(person, period, parameters)
    reduction = ssi_countable_income(
        person,
        period,
        parameters,
        unearned_income=visible + hidden / MONTHS_IN_YEAR,
    ) - where(no_income, 0, counted)
    # 20 CFR 416.1205: savings above the limit end SSI. A spouse's count too.
    resources = p.eligibility.resources
    savings = add(person, year, resources.countable)
    savings = round_to_cents(savings + where(spouse >= 0, savings[partner], 0))
    limit = where(spouse >= 0, resources.limit.couple, resources.limit.individual)
    payment = person("ssi_if_takes_up", period)
    return where(no_savings & (savings > limit), payment, reduction)


class il_tanf_case_unknown(Variable):
    value_type = bool
    entity = Person
    label = "Illinois TANF case left open by what other households' entries hide"
    documentation = (
        "The family keeps its case as the entries leave it. Nothing that they "
        "hide comes back, and no claimed second parent joins."
    )
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = "https://www.dhs.state.il.us/page.aspx?item=15286"  # PM 08-01-07-c

    def formula(person, period, parameters):
        year = period.this_year
        # A person on SSI is outside the case together with a hidden disability
        # benefit. From October 2018 the payment comparison also covers
        # a claimed parent's directly entered disability payment when
        # another household's Social Security total hides it.
        reduction = _ssi_reduction(person, period, parameters)
        benefit = il_tanf_hidden_disability(person, year) > 0
        benefit &= ~il_tanf_receives_ssi(person, period, hidden=reduction)
        if period.start.date >= date(2018, 10, 1):
            benefit &= ~person("is_tax_unit_head_or_spouse", period)
            if np.any(benefit):
                entries = entered_values(person, "social_security_disability", year)
                direct = np.array([value is not None for value in entries or [None]])
                child = person("il_tanf_eligible_child", period) & person(
                    "il_tanf_immigration_status_eligible_person", period
                )
                shared = il_tanf_shared_child_dependent(person, period, child)
                benefit &= ~(direct & shared)
        unit = person.spm_unit
        unknown = unit.any(benefit)
        hidden = _step_hidden(person, "ssi_earned_income", year)
        hidden |= _step_hidden(person, "ssi_marital_earned_income", period)
        if not np.any(hidden):
            return unknown
        # With SSI's earned income hidden, the calculated payment can be too high.
        earnings = person("il_tanf_gross_earned_income", period) > 0
        calculated = (
            person("takes_up_ssi_if_eligible", year)
            & (person("ssi_if_takes_up", period) > 0)
            & ~reported(person, "ssi", period)
        )
        return unknown | (hidden & unit.any(earnings) & unit.any(calculated))


class il_tanf_hidden_ssi_reduction(Variable):
    value_type = float
    dtype = np.float64
    entity = Person
    label = "Calculated SSI lost to income or savings that another person's entries hide, for Illinois TANF"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1382a#b",
        "https://www.law.cornell.edu/cfr/text/20/416.1205",
    )

    def formula(person, period, parameters):
        unknown = person("il_tanf_case_unknown", period)
        return where(unknown, 0, _ssi_reduction(person, period, parameters))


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
        # Add nothing back for a person on SSI or in a unit whose case is open.
        known = ~il_tanf_receives_ssi(person, period)
        known &= ~person("il_tanf_case_unknown", period)
        total = 0
        for source in sources:
            hidden = _hidden_amount(person, source, period.this_year) * known
            amount = person(source, period) + hidden / MONTHS_IN_YEAR
            total = total + max_(amount, 0)
        return total
