from policyengine_us.model_api import *


class fl_tca_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Florida TCA gross earned income after the student exclusion"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://ffic.myflfamilies.com/manual/2400.pdf#page=30",
        "https://ffic.myflfamilies.com/manual/2600.pdf#page=20",
    )
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        # Section 414.095(11)(b): earnings of a child aged 19 or younger who
        # attends high school full time don't count. A payee's earnings do. The
        # earnings of a person outside the filing unit don't count either.
        p = parameters(period).gov.states.fl.dcf.tanf.income.disregard
        age = np.floor(person("age_in_month", period))
        excluded = (
            (age <= p.student_max_age)
            & person("fl_tca_is_full_time_high_school_student", period)
            & ~person("fl_tca_is_payee", period)
        ) | ~person("fl_tca_is_in_filing_unit", period)
        earnings = person("fl_tca_monthly_earned_income", period)
        return where(excluded, 0, earnings)
