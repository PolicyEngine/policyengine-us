from policyengine_us.model_api import *


class fl_tca_pregnancy_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Qualifies for Florida TCA because of pregnancy alone"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        # PDF pages 62-63
        "https://ffic.myflfamilies.com/manual/1410.pdf#page=62",
    )
    documentation = """
    Enter current_pregnancy_month for every month. The model doesn't advance an
    entered month: it carries the same number over to later months.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        p = parameters(period).gov.states.fl.dcf.tanf.eligibility
        # Section 414.095(5): from the ninth month, or from the seventh with a
        # physician's order against work. The pregnant person must also
        # meet the citizenship rule in section 414.095(2)(a)1.
        first_month = where(
            person("fl_tca_has_verified_pregnancy_work_restriction", period),
            p.pregnancy_month_with_work_restriction,
            p.pregnancy_month,
        )
        month = person("current_pregnancy_month", period)
        citizen = person("is_citizen_or_legal_immigrant", period.this_year)
        pregnant = person("is_pregnant", period.this_year)
        return pregnant & (month >= first_month) & citizen
