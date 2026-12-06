from policyengine_us.model_api import *


def _cents(amount):
    # Income inputs use float32. Recover cents before adding worksheet amounts.
    return np.rint(amount.astype(np.float64) * 100)


def _worksheet_dollars(cents):
    return max_(cents, 0) // 100


def _exempt_student(person, period, p):
    if not p.disregard_student_earnings:
        return False
    year = period.this_year
    age = person("age", year)
    birth_month = person("social_security_birth_month", year)
    # Annual age is age at year end. The exclusion continues through the
    # birthday month when the birth month is known.
    age_eligible = (age < 18) | ((age == 18) & (period.start.month <= birth_month))
    return (
        age_eligible
        & person("mi_fip_attends_qualifying_school", period)
        & person("mi_fip_lives_with_caregiver", period)
    )


def _worksheet_earnings(person, period, p):
    exempt = _exempt_student(person, period, p)
    gross = person("tanf_gross_earned_income", period)
    if has_input_for_period(person.simulation, "tanf_gross_earned_income", period):
        wages = gross
        self_employment = np.zeros_like(gross)
    else:
        wages = add(person, period, ["employment_income_before_lsr"])
        self_employment = sum(
            max_(add(person, period, [source]), 0)
            for source in (
                "self_employment_income_before_lsr",
                "sstb_self_employment_income_before_lsr",
            )
        )
    wages = _cents(where(exempt, 0, wages))
    self_employment = _cents(where(exempt, 0, self_employment))
    flat_disregard = min_(max_(wages + self_employment, 0), p.disregard.flat * 100)
    return wages, self_employment, flat_disregard


def _net_worksheet_earnings(wages, self_employment, flat_disregard, rate):
    # C1-C5 and D1-D5 enter separate gross sources and the sum of each
    # member's capped flat disregard. C6 and D6 use the group remainder.
    remainder = max_(
        _worksheet_dollars(wages)
        + _worksheet_dollars(self_employment)
        - _worksheet_dollars(flat_disregard),
        0,
    )
    return remainder - np.floor(remainder * rate)


def person_earned_income(person, period, p, rate):
    if p.drop_worksheet_cents:
        return _net_worksheet_earnings(*_worksheet_earnings(person, period, p), rate)
    gross = person("tanf_gross_earned_income", period)
    gross = where(_exempt_student(person, period, p), 0, gross)
    return max_(gross - p.disregard.flat, 0) * (1 - rate)


def group_earned_income(spm_unit, period, p, person_variable, rate):
    person = spm_unit.members
    net = person(person_variable, period)
    if not p.drop_worksheet_cents or has_input_for_period(
        spm_unit.simulation, person_variable, period
    ):
        return spm_unit.sum(net)
    entries = _worksheet_earnings(person, period, p)
    return _net_worksheet_earnings(*(spm_unit.sum(entry) for entry in entries), rate)


def countable_unearned_income(spm_unit, period, parameters):
    p = parameters.gov.states.mi.mdhhs.fip.income
    person = spm_unit.members
    gross = person("tanf_gross_unearned_income", period)
    if not p.drop_worksheet_cents:
        return spm_unit.sum(gross)
    if has_input_for_period(spm_unit.simulation, "tanf_gross_unearned_income", period):
        return _worksheet_dollars(spm_unit.sum(_cents(gross)))

    sources = getattr(
        p, "unearned_sources", parameters.gov.hhs.tanf.cash.income.sources.unearned
    )
    gross = sum(_cents(add(person, period, [source])) for source in sources)
    support = max_(_cents(add(person, period, ["child_support_received"])), 0)
    direct = 0
    if p.exclude_direct_child_support:
        direct = np.clip(
            _cents(person("mi_fip_direct_child_support", period)), 0, support
        )
    voluntary = np.clip(
        _cents(person("mi_fip_voluntary_child_support", period)), 0, support - direct
    )
    # C8 and D8 enter countable unearned income. C10 and D10 take one
    # voluntary-support disregard for the group.
    countable = _worksheet_dollars(spm_unit.sum(gross - direct))
    disregard = min_(
        _worksheet_dollars(spm_unit.sum(voluntary)), p.voluntary_child_support_disregard
    )
    return max_(countable - disregard, 0)
