from policyengine_us.model_api import *


class ne_adc_student_earnings_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Nebraska ADC student with exempt earnings"
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://nebraskalegislature.gov/laws/statutes.php?statute=68-1726",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_468.pdf/223#page=27",
    )
    documentation = (
        "The SPM unit represents the ADC budget unit. By default, members "
        "through age 18 who attend school are treated as children. Override "
        "this classification for a student treated as an adult by ADC, "
        "such as an emancipated minor parent."
    )

    def formula(person, period, parameters):
        year = period.this_year
        age = person("age", year)
        in_school = (
            person("is_in_secondary_school", year)
            | person("is_full_time_student", year)
            | person("is_part_time_college_student", year)
            | person("technical_institution_student", year)
        )
        p = parameters(period).gov.states.ne.dhhs.adc.income
        return (age < p.student_earnings_exclusion_age_limit + 1) & in_school
