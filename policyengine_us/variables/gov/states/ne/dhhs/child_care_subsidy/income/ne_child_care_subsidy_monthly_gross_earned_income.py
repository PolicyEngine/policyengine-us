from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def annual_earned_income(spm_unit, period, parameters):
    year = period.this_year
    if has_input_for_period(
        spm_unit.simulation, "ne_child_care_subsidy_gross_earned_income", year
    ):
        return np.round(
            spm_unit("ne_child_care_subsidy_gross_earned_income", year).astype(
                np.float64
            ),
            2,
        )
    p = parameters(period).gov.states.ne.dhhs.child_care_subsidy.income
    person = spm_unit.members
    member = person("ne_child_care_subsidy_family_member", period)
    # Sum annual cents in double precision before taking a twelfth.
    earned = np.zeros(person.count, dtype=np.float64)
    for source in p.sources.earned:
        amount = person(source, year).astype(np.float64)
        earned = np.add(earned, np.round(amount, 2))
    age = person("age", year)
    in_school = (
        person("is_in_k12_school", year)
        | person("is_full_time_student", year)
        | person("is_part_time_college_student", year)
        | person("technical_institution_student", year)
    )
    # 392 NAC 2-010.04(17) excludes only a child's earnings, so a unit
    # head or spouse (e.g., a teen parent) keeps their wages counted.
    is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
    # In a separate applicant family the linked parents head that
    # family even when their own parents claim them as dependents.
    separate = spm_unit.project(spm_unit.any(~member))
    applicant_parent = separate & member & person("is_parent", year)
    excluded_student = (
        in_school
        & ~is_head_or_spouse
        & ~applicant_parent
        & (age < p.student_earner_age_threshold + 1)
    )
    # Net self-employment inputs approximate statutory gross receipts less
    # allowable expenses; military income cannot isolate excluded combat pay.
    annual = spm_unit.sum(earned * member * ~excluded_student)
    return np.round(annual, 2)


class ne_child_care_subsidy_monthly_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    label = "Nebraska Child Care Subsidy monthly gross earned income"
    defined_for = StateCode.NE
    reference = (
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=3",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=4",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=11",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=13",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=14",
    )

    def formula(spm_unit, period, parameters):
        return annual_earned_income(spm_unit, period, parameters) / MONTHS_IN_YEAR
