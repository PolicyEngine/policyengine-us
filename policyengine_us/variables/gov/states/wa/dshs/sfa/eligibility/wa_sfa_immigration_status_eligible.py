from policyengine_us.model_api import *


class wa_sfa_immigration_status_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Washington State Family Assistance immigration status eligible"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        # WAC 388-400-0010(2)(a)-(b): qualified aliens in the 5-year bar and
        # nonqualified aliens who live in Washington.
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-400-0010",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0001",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-424-0015",
    )
    # The 19-20 year old student pathway (WAC 388-400-0010(2)(c)) and the
    # caretaker-relative pathway (2)(d) are modeled separately via
    # wa_sfa_student_pathway_eligible. Not tracked at the moment: nonqualified
    # statuses other than temporary protected status, T/U-visa and VAWA
    # survivors of certain crimes, and pregnant women convicted of multi-state
    # fraud.

    def formula(person, period, parameters):
        is_qualified = person("is_citizen_or_legal_immigrant", period.this_year)
        status = person("immigration_status", period.this_year).decode_to_str()
        p = parameters(period).gov.states.wa.dshs.sfa
        is_listed_nonqualified = np.isin(status, p.nonqualified_immigration_statuses)
        tanf_immigration_eligible = person(
            "wa_tanf_immigration_status_eligible", period
        )
        return (is_qualified | is_listed_nonqualified) & ~tanf_immigration_eligible
