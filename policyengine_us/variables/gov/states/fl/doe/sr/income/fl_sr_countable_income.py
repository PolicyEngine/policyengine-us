from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.doe.sr.eligibility.fl_sr_child_only_unit import (
    child_only_members,
)


def definition(person, source):
    """Return the variable that holds a source."""
    return person.entity.get_variable(source)


def whole_cents(person, source, period):
    """Return each person's yearly amount of a source in whole cents, in 64 bits.

    Storing an amount in 32 bits moves it a fraction of a cent. Counting whole
    cents keeps these errors from adding up across sources and people.
    """
    stored = person(source, period)
    cents = np.round(stored.astype(np.float64), 2)
    # From $131,072 two cents can share a stored amount: count the lower one.
    lower = cents - 0.01
    cents = where(lower.astype(np.float32) == stored, lower, cents)
    parts = definition(person, source).adds
    if not isinstance(parts, list) or has_input_for_period(
        person.simulation, source, period
    ):
        return cents
    # The model adds the parts of a source, such as taxable and tax-exempt
    # pensions, in 32 bits, which can move the sum by a cent. Add their cents.
    total = sum(whole_cents(person, part, period) for part in parts)
    # Keep the stored amount if it isn't the sum of the parts, as when a reform
    # abolishes a source.
    return where(np.abs(total - stored) < 0.1, total, cents)


class fl_sr_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida School Readiness countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/laws/statutes/2025/1002.81",
        "https://www.elcduval.org/wp-content/uploads/2025/07/Rule-6M-4.400_Frequently-Asked-Questions.pdf#page=1",
        "https://flrules.elaws.us/fac/6m-4.200",
    )

    # Preserve the family total for the sliding fee scale and direct inputs.
    dtype = np.float64

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.doe.sr.income
        sources = p.sources
        person = spm_unit.members
        # Fla. Stat. 1002.81(7) counts gross income from adults and excludes
        # earnings of students who meet both enrollment requirements.
        is_adult = ~person("is_child", period.this_year)
        placed, count = child_only_members(spm_unit, period, parameters)
        family_adult = is_adult & spm_unit.project(count == 0)
        temporary = person("fl_sr_temporary_overtime", period.this_year)
        overtime = max_(np.round(temporary.astype(np.float64), 2), 0)
        enrollment = person("fl_sr_school_enrollment", period)
        school = enrollment.possible_values
        is_disabled = person("is_disabled", period.this_year)
        qualifying_enrollment = (enrollment == school.HIGH_SCHOOL) | (
            is_disabled & (enrollment == school.OTHER_SCHOOL)
        )
        qualifying_student = qualifying_enrollment & person(
            "fl_sr_student_history_qualifies", period
        )
        earned_sources = p.student_earned_income_sources
        # Sum in annual dollars before prorating, keeping monthly sources
        # such as SSI specific to the month being tested.
        annual_income = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            if definition(person, source).definition_period == YEAR:
                amount = whole_cents(person, source, period.this_year)
            else:
                monthly_amount = person(source, period).astype(np.float64)
                amount = np.round(monthly_amount * MONTHS_IN_YEAR, 2)
            exclude_for_student = qualifying_student & (source in earned_sources)
            # Fla. Stat. 1002.81(7) counts gross income, so a farm loss
            # cannot reduce other income.
            if source in ("miscellaneous_income", "farm_operations_income"):
                amount = max_(amount, 0)
            elif source == "employment_income":
                amount = amount - min_(max_(amount, 0), overtime)
            counted = placed | (family_adult & ~exclude_for_student)
            annual_income += where(counted, amount, 0)
        # An averaging election (26 USC 1301) is part of the family's farm income.
        # Count the part that exceeds the farm profit entered.
        year = period.this_year
        earner = placed | (family_adult & ~qualifying_student)
        profit = max_(whole_cents(person, "farm_operations_income", year), 0)
        elected = max_(whole_cents(person, "farm_income", year), 0)
        unreported = max_(
            spm_unit.sum(where(earner, elected, 0))
            - spm_unit.sum(where(earner, profit, 0)),
            0,
        )
        return (spm_unit.sum(annual_income) + unreported) / MONTHS_IN_YEAR
