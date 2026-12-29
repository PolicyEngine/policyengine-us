from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.il.dhs.ccap.eligibility.il_ccap_parent_meets_working_requirements import (
    attends_school_full_time,
    parent_is_working,
)
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    entered_values,
)

# Keep these parts in sync with each variable's adds list.
_INCOME_PARTS = {
    "pension_income": ["tax_exempt_pension_income", "taxable_pension_income"],
    "tax_exempt_pension_income": [
        "tax_exempt_public_pension_income",
        "tax_exempt_private_pension_income",
    ],
    "taxable_pension_income": [
        "taxable_public_pension_income",
        "taxable_private_pension_income",
    ],
    "interest_income": ["tax_exempt_interest_income", "taxable_interest_income"],
    "dividend_income": ["ordinary_dividend_income"],
    "ordinary_dividend_income": [
        "qualified_dividend_income",
        "non_qualified_dividend_income",
    ],
    "earned_income": [
        "employment_income",
        "self_employment_income",
        "sstb_self_employment_income",
    ],
}


def _to_the_cent(amount):
    """Read a stored 32-bit yearly amount to the nearest cent.

    At $131,072 and above, two cents can share a stored number. Without
    a verified original wage, retain the lower cent.
    """
    cents = np.round(amount.astype(np.float64) * 100)
    cent_below = (cents - 1) / 100
    return where(cent_below.astype(np.float32) == amount, cent_below, cents / 100)


def _entries(population, name, period):
    """An array replacement supersedes all the original rows."""
    simulation = population.simulation
    holder = simulation.get_holder(name)
    replacements = getattr(holder, "_ltss_set_inputs", None) or ()
    if any(
        when == period and branch in simulation._get_visible_branch_names()
        for branch, when in replacements
    ):
        return None
    return entered_values(population, name, period)


def _wages(person, year):
    name = "employment_income"
    base = "employment_income_before_lsr"
    stored = person(name, year)
    fallback = _to_the_cent(stored)
    if not np.any(stored >= 131_072):
        return fallback
    simulation = person.simulation
    situation = (
        simulation.situation_input
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    if simulation.reform or situation.get("axes"):
        return fallback
    values = _entries(person, name, year)
    if values is None:
        return fallback
    if not has_input_for_period(simulation, name, year):
        if (
            not has_input_for_period(simulation, base, year)
            or _entries(person, base, year) is None
        ):
            return fallback
        unchanged = (
            (person(base, year) == stored)
            & (person("employment_income_behavioral_response", year) == 0)
            & (person("employer_payroll_tax_fixed_employer_cost_change", year) == 0)
        )
    else:
        unchanged = True
    original = np.array(
        [value if isinstance(value, (int, float)) else np.nan for value in values],
        dtype=np.float64,
    )
    valid = (
        unchanged
        & (original >= 131_072)
        & np.isfinite(original)
        & (original == np.round(original, 2))
        & (original.astype(np.float32) == stored)
    )
    return where(valid, original, fallback)


def _yearly_to_the_cent(person, variable, year):
    """Read a person's yearly amount to the cent, part by part if it is a sum.

    The stored 32-bit sum of two pensions can read a cent high or low. Reading
    each part to the cent and adding in 64-bit avoids rounding that sum.
    A directly reported total overrides its parts for that person only.
    """
    if variable == "employment_income":
        return _wages(person, year)
    parts = _INCOME_PARTS.get(variable)
    if parts is None:
        return _to_the_cent(person(variable, year))
    direct = has_input_for_period(person.simulation, variable, year)
    if direct:
        total = _to_the_cent(person(variable, year))
        entries = _entries(person, variable, year)
        if entries is None:
            return total
        supplied = np.array([value is not None for value in entries])
        if np.all(supplied):
            return total
    amount = np.zeros(person.count, dtype=np.float64)
    for part in parts:
        amount += _yearly_to_the_cent(person, part, year)
    return where(supplied, total, amount) if direct else amount


def yearly_amount(spm_unit, period, parameters, variable, annual_amount):
    """Prefer this family's entered monthly cents over the annual calculation."""
    if not has_input_for_period(spm_unit.simulation, variable, period):
        return annual_amount(spm_unit, period, parameters)
    month = spm_unit(variable, period).astype(np.float64)
    entered = np.round(month, 2) * MONTHS_IN_YEAR
    rows = _entries(spm_unit, variable, period)
    if rows is None:
        return entered
    supplied = np.array([value is not None for value in rows])
    if np.all(supplied):
        return entered
    return where(supplied, entered, annual_amount(spm_unit, period, parameters))


def _student_claimers(person, period, parameters, role):
    # 23 Ill. Adm. Code 2060.230(c)(5), (9). Teen pupils qualify
    # as working families. Only the school or training route adds income.
    year = period.this_year
    limit = parameters(period).gov.states.il.dhs.ccap.age_limit.teen_parent
    teen_pupil = (person("age", year) <= limit) & (
        person("is_in_k12_school", year) | person("is_in_secondary_school", year)
    )
    student = (
        (role == role.possible_values.RESPONSIBLE)
        & attends_school_full_time(person, year)
        & ~parent_is_working(person, period)
        & ~teen_pupil
    )
    filer = person("is_tax_unit_head_or_spouse", year)
    same_return = person.tax_unit.any(student & person("is_tax_unit_dependent", year))
    # A separate filing identifies no particular claiming return.
    other_return = person.spm_unit.any(
        student & filer & person("claimed_as_dependent_on_another_return", year)
    )
    return filer & (role == role.possible_values.OUTSIDE) & (same_return | other_return)


def il_ccap_annual_eligibility_income(spm_unit, period, parameters):
    return il_ccap_annual_countable_income(
        spm_unit, period, parameters, include_claimers=True
    )


def il_ccap_annual_countable_income(
    spm_unit, period, parameters, include_claimers=False
):
    """Countable income for the year, added up in 64-bit from whole cents."""
    p = parameters(period).gov.states.il.dhs.ccap.income
    person = spm_unit.members

    def yearly(variable):
        return _yearly_to_the_cent(person, variable, period.this_year)

    role = person("il_ccap_resolved_family_role", period.this_year)
    member = role != role.possible_values.OUTSIDE
    if include_claimers and period.start.year >= 2026:
        member |= _student_claimers(person, period, parameters, role)
    # IDHS 01.02.03 exempts child earnings except for the applicant parent.
    applicant = role == role.possible_values.RESPONSIBLE
    gross_income = np.zeros(person.count, dtype=np.float64)
    for source in p.countable_income.sources:
        gross_income += yearly(source)
    child_earnings = (
        (yearly("earned_income") + yearly("farm_operations_income"))
        * person("is_child", period.this_year)
        * ~applicant
    )
    child_support_paid = yearly("child_support_expense")
    return max_(
        spm_unit.sum(
            member
            * (
                gross_income
                - child_earnings
                - child_support_paid * p.deductions.child_support_rate
            )
        ),
        0,
    )


class il_ccap_countable_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Illinois Child Care Assistance Program (CCAP) countable income"
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=10163",
        "https://www.dhs.state.il.us/page.aspx?item=10160",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        return (
            il_ccap_annual_countable_income(spm_unit, period, parameters)
            / MONTHS_IN_YEAR
        )
