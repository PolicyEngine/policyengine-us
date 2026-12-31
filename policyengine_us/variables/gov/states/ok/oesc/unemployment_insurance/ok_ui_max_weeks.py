from policyengine_us.model_api import *


class ok_ui_max_weeks(Variable):
    """Maximum weeks of Oklahoma regular Unemployment Insurance benefits under
    40 O.S. 1-231.

    Section 1-231(A) averages the Commission's weekly continued claims over
    the thirteen file weeks beginning with the first file week ending in July
    of the year before the claim is filed. Section 1-231(B) applies the
    result to claims submitted during the calendar year, from January 1,
    2025: 16 weeks at or below 5,000 average claims, two more weeks for each
    15,000-claim increment above 5,000, and at most 20 weeks. The model adds
    two weeks only for each full increment, as the Commission applies the
    rule. Parameters are read on January 1, the date the year's average
    takes effect. The 26 weeks that 1-231(B)(2) provides while weekly
    continued claims exceed 40,000 are not modeled.
    """

    value_type = int
    entity = Person
    label = "Oklahoma UI maximum benefit duration"
    unit = "week"
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        # PDF pages 53-54
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=53",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.oesc.unemployment_insurance.duration
        # Candidate: us-ok:ui-duration-claims-increments
        return p.weeks_by_average_continued_claims.calc(p.average_continued_claims)
