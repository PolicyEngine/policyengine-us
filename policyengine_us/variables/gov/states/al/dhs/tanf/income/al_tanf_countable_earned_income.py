from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable


def _recover_monthly_f64(values):
    """Recover exact float64 monthly cents or annual-cent/12 shares from float32."""
    raw_f64 = values.astype(np.float64)
    if values.dtype != np.float32:
        return raw_f64
    monthly_cents = np.round(raw_f64, 2)
    is_monthly_cent = monthly_cents.astype(np.float32) == values
    a12 = np.round(raw_f64 * MONTHS_IN_YEAR, 2)
    annual_prorated = a12 / MONTHS_IN_YEAR
    is_annual_cent = (annual_prorated.astype(np.float32) == values) | (
        (a12.astype(np.float32) / np.float32(MONTHS_IN_YEAR)) == values
    )
    return where(
        is_monthly_cent,
        monthly_cents,
        where(is_annual_cent, annual_prorated, raw_f64),
    )


def _monthly_exact_f64(entity, variable_name, period):
    """Read an income or expense in float64 without float32 annual/12 double rounding."""
    var = entity.simulation.tax_benefit_system.variables[variable_name]
    if var.definition_period == YEAR:
        annual = entity(variable_name, period.this_year).astype(np.float64)
        return np.round(annual, 2) / MONTHS_IN_YEAR
    return _recover_monthly_f64(entity(variable_name, period))


class al_tanf_countable_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Alabama TANF countable earned income"
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=24",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        # Per Ala. Admin. Code r. 660-2-2-.30(2) (effective 05/15/2022), earned
        # income deductions are: (a) disregard all earnings from timely reported
        # new employment for the first twelve months, then thereafter (b) deduct
        # the first 30% of gross earnings, and (c) child care / incapacitated
        # adult care costs.
        #
        # The 12-month new-employment disregard in (a) depends on how long each
        # earner has held their current job, which is not available in the input
        # data, so it is not modeled here; this assumes established (>12-month)
        # employment, under which only the 30% work expense and care-cost
        # deductions in (b) and (c) apply.
        p = parameters(period).gov.states.al.dhs.tanf.income
        person = spm_unit.members
        # Read tanf_gross_earned_income unconditionally so Core tracks the
        # dependency for branch invalidation when a branch overrides it.
        monthly_gross = person("tanf_gross_earned_income", period)
        if has_input_for_period(
            person.simulation, "tanf_gross_earned_income", period
        ) or reform_changed_variable(
            person.simulation.tax_benefit_system,
            "tanf_gross_earned_income",
            period,
        ):
            person_gross_clean = _recover_monthly_f64(monthly_gross)
        else:
            # Preserve annual-source cents before monthly division and
            # aggregation so high-dollar annual wages do not lose cents to
            # float32 /12 double rounding before each earner's 30% deduction
            # per DHR Public Assistance Payment Manual §3115(B)(1).
            sources = parameters(period).gov.hhs.tanf.cash.income.sources.earned
            person_gross_clean = np.zeros(person.count, dtype=np.float64)
            for source in sources:
                person_gross_clean = person_gross_clean + _monthly_exact_f64(
                    person, source, period
                )
        raw_work_expense = person_gross_clean * float(p.work_expense_rate)
        person_work_expense = (
            np.sign(raw_work_expense)
            * np.floor(np.round(np.abs(raw_work_expense) * 100, 6) + 0.5)
            / 100
        )
        gross_earned = spm_unit.sum(person_gross_clean)
        work_expense = spm_unit.sum(person_work_expense)
        # Per r. 660-2-2-.30(2)(c), the cost (on an as-paid basis) of child
        # care or care for an incapacitated adult living in the same home
        # and receiving FA is deducted from earned income, with no cap.
        childcare_expenses = _monthly_exact_f64(spm_unit, "childcare_expenses", period)
        adult_care_expenses = spm_unit.sum(
            _monthly_exact_f64(person, "care_expenses", period)
        )
        return max_(
            gross_earned - work_expense - childcare_expenses - adult_care_expenses,
            0,
        )
