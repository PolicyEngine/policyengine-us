from policyengine_us.model_api import *


class va_ccsp_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Virginia Child Care Subsidy Program countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section40/",
        "https://ris.dls.virginia.gov/uploads/22VAC40/dibr/VDOE%20Child%20Care%20Program%20Guidance%20Manual%205.3.2023-20240822104447.pdf#page=57",
    )

    def formula(spm_unit, period, parameters):
        return monthly_income(spm_unit, period, parameters)


def _source_rules(spm_unit, period, parameters):
    p = parameters(period).gov.states.va.dss.ccsp.income.countable_income
    person = spm_unit.members
    member = person("va_ccsp_family_member", period.this_year)
    # 8VAC20-790-40(H) excludes earnings of members under 18.
    adult_member = member & (person("age", period.this_year) >= 18)
    return p, member, adult_member


def stored_cents(amount):
    """Recover whole cents only if they round-trip to the stored value."""
    value = amount.astype(np.float64)
    cents = np.rint(value * 100)
    rounded = cents / 100
    matches = rounded.astype(amount.dtype) == amount
    # Two cent entries can have the same float32 representation.
    ambiguous = (((cents - 1) / 100).astype(amount.dtype) == amount) | (
        ((cents + 1) / 100).astype(amount.dtype) == amount
    )
    return where(matches, cents, value * 100), ambiguous


def annual_caretaker_income(spm_unit, period, parameters):
    p, member, adult_member = _source_rules(spm_unit, period, parameters)
    person = spm_unit.members
    total = np.zeros(spm_unit.count, dtype=np.float64)
    ambiguous = np.zeros_like(member, dtype=bool)
    for sources, included, sign in (
        (p.earned_sources, adult_member, 1),
        (p.unearned_sources, member, 1),
        (p.subtracts, member, -1),
    ):
        for source in sources:
            amount, uncertain = stored_cents(person(source, period.this_year))
            ambiguous |= included & uncertain
            total += sign * spm_unit.sum(amount * included)
    return total / 100, spm_unit.any(ambiguous)


def monthly_income(spm_unit, period, parameters):
    p, member, adult_member = _source_rules(spm_unit, period, parameters)
    person = spm_unit.members
    earned_per_person = add(person, period, p.earned_sources)
    adult_earned_income = spm_unit.sum(earned_per_person * adult_member)

    def family_total(sources):
        # Keep add's source-by-source aggregation order at income boundaries.
        total = 0
        for source in sources:
            total = total + spm_unit.sum(person(source, period) * member)
        return total

    unearned_income = family_total(p.unearned_sources)
    deductions = family_total(p.subtracts)
    return adult_earned_income + unearned_income - deductions
