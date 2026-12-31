from policyengine_us.model_api import *
from policyengine_us.variables.input.employer_payroll import payroll_value


def ma_paid_leave_covered_year_fraction(period, parameters):
    months = period.get_subperiods(MONTH)
    covered = 0
    for month in months:
        p = parameters(month).gov.states.ma.tax.payroll.paid_leave
        if p.family_rate > 0 or p.medical_rate > 0:
            covered += 1
    # A zero annual rate needs no adjustment to annual wages.
    return covered / len(months) if covered else 1


def _pay_in_dollars(values):
    # Recover representable cents once, before prorating or dividing by months.
    return np.rint(values.astype(np.float64) * 100) / 100


def _covered_pay(person, period, fraction):
    if period.start.year == 2019 and fraction < 1:
        return _pay_in_dollars(person("ma_paid_leave_2019_q4_wages", period))
    return _pay_in_dollars(person("employment_income", period)) * fraction


def _entered(person, period, name):
    """Core fills omitted people in an input array with zero."""
    sim = person.simulation
    holder = sim.get_holder(name)
    if period not in holder.get_input_periods(sim.branch_name):
        return False
    situation = sim.situation_input or getattr(sim, "_ltss_builder_input", None)
    rows = (situation or {}).get("people", {})
    if not rows:
        return True
    supplied = []
    for row in rows.values():
        entry = row.get(name)
        if isinstance(entry, dict):
            entry = entry.get(str(period), entry.get(period.start.year))
        supplied.append(entry is not None)
    # A set_input array with no matching situation entries covers everyone,
    # including any explicit zeroes.
    if not any(supplied):
        return True
    return np.resize(supplied, person.count) | (person(name, period) != 0)


def ma_paid_leave_amounts(person, period, parameters):
    """Return the permitted deduction and mandatory employer contribution."""
    terms = []
    months = period.get_subperiods(MONTH)
    for month in months:
        p = parameters(month).gov.states.ma.tax.payroll.paid_leave
        if p.family_rate > 0 or p.medical_rate > 0:
            terms.append(
                (
                    p.family_rate,
                    p.medical_rate,
                    p.family_employee_share,
                    p.medical_employee_share,
                    p.employer_headcount_threshold,
                )
            )
    fraction = len(terms) / len(months) if terms else 1
    cap = parameters(period).gov.irs.payroll.social_security.cap
    wages = person("ma_paid_leave_taxable_wages", period)
    employee = person("ma_employee_paid_leave_contribution_rate", period).astype(
        np.float64
    )
    employer = person("ma_employer_paid_leave_contribution_rate", period).astype(
        np.float64
    )
    base_input = _entered(person, period, "ma_paid_leave_taxable_wages")
    employee_input = _entered(
        person, period, "ma_employee_paid_leave_contribution_rate"
    )
    employer_input = _entered(
        person, period, "ma_employer_paid_leave_contribution_rate"
    )
    excluded = person("ma_paid_leave_excluded", period)
    if (
        len(set(terms)) <= 1
        and base_input is False
        and employee_input is False
        and employer_input is False
    ):
        base = where(excluded, 0, wages.astype(np.float64))
        return base * employee / fraction, base * employer / fraction

    pay = max_(0, _covered_pay(person, period, fraction))
    base = where(base_input, _pay_in_dollars(wages), min_(pay, cap))
    base = where(excluded, 0, base)
    reported = person("employer_ma_paid_leave_covered_workers", period)
    covered = where(reported == -1, person("employer_headcount", period), reported)
    monthly = pay / max(1, len(terms))
    remaining = base
    permitted = mandatory = 0
    for family, medical, family_share, medical_share, threshold in terms:
        # A reported annual base alone provides no pay dates. Spread it
        # evenly, while inferred bases are exhausted in pay order.
        taxable = where(base_input, base / len(terms), min_(monthly, remaining))
        remaining = max_(0, remaining - taxable)
        permitted += taxable * (family * family_share + medical * medical_share)
        required = family * (1 - family_share) + medical * (1 - medical_share)
        mandatory += taxable * where(covered >= threshold, required, 0)
    return (
        where(employee_input, base * employee / fraction, permitted),
        where(employer_input, base * employer / fraction, mandatory),
    )


class ma_paid_leave_2019_q4_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML wages paid in the fourth quarter of 2019"
    documentation = (
        "Covered gross wages paid October through December 2019, before "
        "the Social Security wage cap. If omitted, the contribution "
        "calculation assumes equal pay in each active month."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA
    end = "2019-12-31"
    reference = (
        "https://www.mass.gov/news/notice-to-massachusetts-employers-about-pfml-delay"
    )

    def formula_2019(person, period, parameters):
        wages = _pay_in_dollars(person("employment_income", period))
        estimate = wages * ma_paid_leave_covered_year_fraction(period, parameters)
        return payroll_value(person, period, "ma_paid_leave_2019_q4_wages", estimate)


class ma_paid_leave_excluded(Variable):
    value_type = bool
    entity = Person
    label = "Employment outside Massachusetts PFML coverage"
    documentation = (
        "Set to true for employment outside PFML, including "
        "employment by a municipality that has not opted in under chapter "
        "175M section 10. This excludes all jobs for the person. For mixed "
        "coverage, leave this false and enter only capped covered pay in "
        "ma_paid_leave_taxable_wages. Coverage is not inferred from occupation."
    )
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.MA
    reference = "https://malegislature.gov/Laws/GeneralLaws/PartI/TitleXXII/Chapter175M/Section10"


class ma_paid_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML taxable wages"
    documentation = (
        "Wages subject to Massachusetts PFML contributions, including federal "
        "pre-tax payroll deductions and capped at the Social Security "
        "contribution and benefit base. Absent reported 2019 fourth-quarter "
        "wages, assume equal monthly pay and count only active months in "
        "partial years, including hypothetical rate repeals. Full-year "
        "coverage uses annual earnings even in 2019."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        fraction = ma_paid_leave_covered_year_fraction(period, parameters)
        wages = _covered_pay(person, period, fraction)
        excluded = person("ma_paid_leave_excluded", period)
        wages = where(excluded, 0, wages)
        return min_(
            max_(0, wages), parameters(period).gov.irs.payroll.social_security.cap
        )


class employer_total_ma_paid_leave_taxable_wages(Variable):
    value_type = float
    entity = Person
    label = "Employer total Massachusetts PFML taxable wages"
    documentation = (
        "Aggregate employer wages subject to Massachusetts PFML contributions "
        "for employer-only payroll tax calculations. Supply wages paid during "
        "the covered quarter in 2019, after applying the annual cap to "
        "each worker's covered wages."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        estimate = person("employer_ma_paid_leave_wage_estimate", period)
        return payroll_value(
            person, period, "employer_total_ma_paid_leave_taxable_wages", estimate
        )


class employer_ma_paid_leave_covered_wages(Variable):
    value_type = float
    entity = Person
    label = "Massachusetts PFML covered wages used for employer totals"
    documentation = (
        "Uses reported covered wages when available. In partial years, estimates "
        "covered wages from equal monthly gross payroll, limited by "
        "annual taxable Social Security payroll when available. If the only "
        "reported payroll is already capped, prorates that total. "
        "Supply covered wages for an exact total with individual wage caps."
    )
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        return max_(0, person("employer_total_ma_paid_leave_taxable_wages", period))


class employer_ma_paid_leave_wage_estimate(Variable):
    value_type = float
    entity = Person
    label = "Estimated Massachusetts PFML covered wages for employer totals"
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        ss_wages = max_(
            0, person("employer_total_taxable_earnings_for_social_security", period)
        )
        estimate = ss_wages
        fraction = ma_paid_leave_covered_year_fraction(period, parameters)
        if fraction < 1:
            cap = parameters(period).gov.irs.payroll.social_security.cap
            gross_wages = person("employer_total_payroll_tax_gross_wages", period)
            gross_wages = where(gross_wages > 0, gross_wages, ss_wages)
            headcount = person("employer_headcount", period)
            limit = where(ss_wages > 0, ss_wages, headcount * cap)
            estimate = min_(fraction * gross_wages, limit)
        return estimate
