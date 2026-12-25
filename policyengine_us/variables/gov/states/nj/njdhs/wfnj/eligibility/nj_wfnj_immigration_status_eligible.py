from policyengine_us.model_api import *


class nj_wfnj_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "New Jersey WFNJ immigration status eligibility"
    definition_period = MONTH
    defined_for = StateCode.NJ
    documentation = """
    Permanent residents, people paroled for a year or more and conditional
    entrants wait five years. Service members, veterans, and their spouses and
    unmarried dependent children don't wait. The rule asks for active duty or
    an honorable discharge, which is_military and is_veteran don't record.
    """
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=59"  # N.J.A.C. 10:90-2.10

    def formula(person, period, parameters):
        year = period.this_year
        status = person("immigration_status", year).decode_to_str()
        subject_to_bar = np.isin(
            status,
            ["LEGAL_PERMANENT_RESIDENT", "PAROLED_ONE_YEAR", "CONDITIONAL_ENTRANT"],
        )
        bar_years = parameters(period).gov.hhs.tanf.five_year_bar_years
        past_bar = person("nj_wfnj_years_since_us_entry", period) >= bar_years

        served = person("is_military", year) | person("is_veteran", year)
        unmarried = person.marital_unit.nb_persons() == 1
        served_or_spouse = person.marital_unit.any(served)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        dependent_child = (
            person("is_tax_unit_dependent", year)
            & unmarried
            & person.tax_unit.any(head_or_spouse & served)
        )
        exempt = served_or_spouse | dependent_child

        # An entry of false for the federal flag also leaves a person out.
        qualified = person("is_citizen_or_legal_immigrant", year)
        return qualified & (~subject_to_bar | past_bar | exempt)
