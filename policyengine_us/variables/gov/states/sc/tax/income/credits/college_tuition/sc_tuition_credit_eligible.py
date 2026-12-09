from policyengine_us.model_api import *


class sc_tuition_credit_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the South Carolina tuition tax credit"
    definition_period = YEAR
    reference = (
        "https://www.scstatehouse.gov/code/t12c006.php",
        "https://dor.sc.gov/sites/dor/files/forms/I319_2025.pdf#page=1",
    )
    defined_for = StateCode.SC

    def formula(person, period, parameters):
        # NOTE: Full-time college enrollment stands in for the 30-credit-hour
        # requirement of S.C. Code § 12-6-3385(B)(3)(b). Form I-319 says the
        # school's full-time standard "is not a factor", so this proxy can
        # overstate who qualifies.
        full_time = person("is_full_time_college_student", period)
        # § 12-6-3385(A)(2)(a) limits the credit to four consecutive years
        # after the student enrolls. Completing the first four years of
        # postsecondary education is the closest available input.
        within_four_years = ~person(
            "has_completed_first_four_years_of_postsecondary_education", period
        )
        # § 12-6-3385(B)(3)(e) excludes students convicted of any felony or
        # any alcohol- or drug-related offense. A felony drug conviction is
        # the part of that group the inputs identify.
        no_felony_drug_conviction = ~person("has_felony_drug_conviction", period)
        # The other student conditions in § 12-6-3385(B)(3) are assumed met.
        return full_time & within_four_years & no_felony_drug_conviction
