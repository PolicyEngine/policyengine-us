from policyengine_us.model_api import *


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

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve the family total for the sliding fee scale and direct inputs.
        self.dtype = np.dtype(np.float64)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.doe.sr.income
        sources = p.sources
        person = spm_unit.members
        # Fla. Stat. 1002.81(7) counts gross income from adults and excludes
        # earnings of students who meet both enrollment requirements.
        is_adult = ~person("is_child", period.this_year)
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
            yearly = person.entity.get_variable(source).definition_period == YEAR
            amount = person(source, period.this_year if yearly else period).astype(
                np.float64
            )
            if not yearly:
                amount = amount * MONTHS_IN_YEAR
            # Storing an amount in 32 bits moves it a fraction of a cent. Count
            # whole cents, so these errors do not add up across the family. From
            # $131,072 two cents can share a stored amount: count the lower one.
            # A source that adds two parts in 32 bits, such as a pension, can
            # already be a cent off when it totals more than $65,536.
            cents = np.round(amount, 2)
            lower = cents - 0.01
            amount = where(lower.astype(np.float32) == amount, lower, cents)
            exclude_for_student = qualifying_student & (source in earned_sources)
            annual_income += where(is_adult & ~exclude_for_student, amount, 0)
        return spm_unit.sum(annual_income) / MONTHS_IN_YEAR
