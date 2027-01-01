from policyengine_us.model_api import add, MONTH, max_, np, where
from policyengine_us.variables.gov.states.co.ssa.oap._precision import (
    PRECISION,
    cents,
    ssi_paid,
)


COLORADO_PAYMENTS = ("co_oap", "co_state_supplement")


def qualifies_by_age_or_disability(person, period, adult_age):
    """Test the payer and a spouse living with them."""
    qualifies = person("is_co_denver_dhs_elderly_disabled", period)
    together = ~person("is_separated", period) & ~person.marital_unit(
        "marital_unit_lived_apart", period
    )
    partner = qualifies & together
    head = person("is_tax_unit_head", period)
    spouse = person("is_tax_unit_spouse", period)
    joint = (head & person.tax_unit.any(partner & spouse)) | (
        spouse & person.tax_unit.any(partner & head)
    )

    # Separate returns can leave only the family's marriage indicator.
    adult_head = head & (person("age", period) >= adult_age)
    family = person.family
    separate = (
        family("is_married", period)
        & ~family.any(spouse)
        & (family.sum(adult_head) == 2)
        & adult_head
        & family.any(partner & adult_head)
    )
    return qualifies | (
        together & (person.marital_unit.any(partner) | joint | separate)
    )


def _reported_zero(person, period, benefit):
    """Match only complete zero reports to the people who supplied them."""
    simulation = person.simulation
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    people = (situation or {}).get("people", {})
    ids = getattr(person, "ids", None)
    if (
        not isinstance(people, dict)
        or len(people) != person.count
        or ids is None
        or len(ids) != person.count
        or set(ids) != set(people)
    ):
        return np.zeros(person.count, dtype=bool)

    default = getattr(simulation, "_ltss_builder_default_period", None)
    year = period.start.year
    months = period.get_subperiods(MONTH)

    def full_year(row):
        if not isinstance(row, dict):
            return False
        entry = row.get(benefit)
        if not isinstance(entry, dict):
            return str(default) == str(period) and np.isscalar(entry) and entry == 0
        if year in entry or str(year) in entry:
            if year in entry and str(year) in entry:
                return False
            value = entry.get(year, entry.get(str(year)))
            return np.isscalar(value) and value == 0
        return all(
            np.isscalar(entry.get(str(month))) and entry[str(month)] == 0
            for month in months
        )

    return np.array([full_year(people[key]) for key in ids], dtype=bool)


def colorado_payment(person, period, parameters, benefit):
    """Count payments received, retaining an applicant's full-year zero."""
    stored = add(person, period, [benefit])
    reported_zero = (stored == 0) & _reported_zero(person, period, benefit)
    # A neighbor's entry can mask a missing grant. Recover it for income
    # only. D.R.M.C. 53-492(k) tests whether the disability would qualify
    # for full benefits, regardless of whether a payment was received.
    calculated = 0
    for month in period.get_subperiods(MONTH):
        p = parameters(month).gov.states.co.ssa
        ssi = person("ssi", month)
        if benefit == "co_oap":
            # 9 CCR 2503-5 3.532, 3.533, 3.581 and 3.553: prorate before
            # rounding, then preserve any award still payable under notice.
            eligible = person("co_oap_eligible", period)
            income = ssi_paid(ssi) + person("co_oap_countable_income", month)
            grant = p.oap.grant_standard - income
            payment = where(grant > PRECISION, max_(grant, p.oap.payment_floor), 0)
            fraction = person("co_oap_first_month_fraction", month)
            prorated = payment * np.clip(fraction, 0, 1)
            rounded = where(ssi > 0, cents(prorated), np.floor(prorated + PRECISION))
            amount = max_(rounded, person("co_oap_grant_under_notice", month))
        else:
            # 9 CCR 2503-5 3.546, 3.548 and 3.549: apply the floor only
            # if the grant is positive in cents.
            eligible = person("co_state_supplement_eligible", month)
            income = ssi + person("co_state_supplement_countable_income", month)
            grant = p.state_supplement.grant_standard - income
            amount = where(
                np.round(grant, 2) > 0,
                max_(grant, p.state_supplement.payment_floor),
                0,
            )
        calculated = calculated + where(eligible, amount, 0)
    return where((stored > 0) | reported_zero, stored, calculated)
