from policyengine_us.model_api import *


def annual_income_cents(spm_unit, period, parameters, monthly_income):
    """Recover cents before combining sources for the initial locality test."""
    year = period.this_year
    person = spm_unit.members
    member = person("va_ccsp_family_member", year)
    adult = person("age", year) >= 18
    p = parameters(period).gov.states.va.dss.ccsp.income.countable_income

    def total(sources, included):
        cents = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            cents += np.rint(person(source, year).astype(np.float64) * 100)
        return spm_unit.sum(cents * included)

    annual = (
        total(p.earned_sources, member & adult)
        + total(p.unearned_sources, member)
        - total(p.subtracts, member)
    )
    name = "va_ccsp_countable_income"
    simulation = spm_unit.simulation
    if not has_input_for_period(simulation, name, period):
        return annual

    # A partial entity input is padded with zeros by Core. When the
    # situation is available, distinguish explicit zeros from missing rows.
    supplied = monthly_income != 0
    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    units = situation.get("spm_units", {})
    if units:
        for row, unit in enumerate(spm_unit.ids):
            value = units.get(unit, {}).get(name)
            if isinstance(value, dict):
                value = value.get(str(period))
            if value is not None:
                supplied[row] = True
    else:
        # A dataset or a plain list of values gives every unit's amount.
        supplied = True
    monthly_cents = np.rint(monthly_income.astype(np.float64) * 100)
    return where(supplied, monthly_cents * MONTHS_IN_YEAR, annual)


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
        p = parameters(period).gov.states.va.dss.ccsp.income.countable_income
        # Per 8VAC20-790-40(H), earnings of a family member younger than 18
        # years of age are excluded from countable income. We sum earned
        # income (wages and self-employment) for adult (18+) members only,
        # and sum unearned income across all members.
        person = spm_unit.members
        # `age` is a YEAR-defined variable; use period.this_year so the
        # monthly formula picks up the annual age rather than age/12.
        member = person("va_ccsp_family_member", period.this_year)
        is_adult = person("age", period.this_year) >= 18
        earned_per_person = add(person, period, p.earned_sources)
        adult_earned_income = spm_unit.sum(earned_per_person * (member & is_adult))

        def family_total(sources):
            # Keep add's source-by-source aggregation order at income boundaries.
            total = 0
            for source in sources:
                total = total + spm_unit.sum(person(source, period) * member)
            return total

        unearned_income = family_total(p.unearned_sources)
        deductions = family_total(p.subtracts)
        return adult_earned_income + unearned_income - deductions
