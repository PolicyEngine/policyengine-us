from policyengine_us.model_api import *


class sc_ssi_state_supplement_immigration_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Meets South Carolina OSS citizenship or immigration requirements"
    documentation = (
        "For the earnings pathway, years_since_us_entry measures time in "
        "qualified status. For a seven-year category, it measures time since "
        "the relevant status was granted. Explicit is_veteran must indicate "
        "service and discharge that qualify under SSI rules. Supply the "
        "adjudicated eligibility for exceptions or status history the model "
        "does not represent."
    )
    reference = (
        "https://www.scstatehouse.gov/coderegs/Chapter%20126.pdf#page=29",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502100",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502106",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502135",
        "https://secure.ssa.gov/poms.nsf/lnx/0500502140",
    )

    def formula(person, period, parameters):
        year = period.this_year
        ssi = parameters(period).gov.ssa.ssi
        status = person("immigration_status", year)
        statuses = status.possible_values
        citizen = status == statuses.CITIZEN
        qualified = np.isin(
            status.decode_to_str(), ssi.eligibility.status.qualified_noncitizen_status
        )
        years = person("years_since_us_entry", year)
        quarters = person("sc_ssi_state_supplement_credited_quarters", year)
        earned_eligibility = (
            (status == statuses.LEGAL_PERMANENT_RESIDENT)
            & (years >= 5)
            & (quarters >= ssi.income.sources.qualifying_quarters_threshold)
        )

        time_limited = (
            (status == statuses.REFUGEE)
            | (status == statuses.ASYLEE)
            | (status == statuses.DEPORTATION_WITHHELD)
            | (status == statuses.CUBAN_HAITIAN_ENTRANT)
        ) & (years <= 7)

        veteran = person("is_veteran", year) & has_input_for_period(
            person.simulation, "is_veteran", year
        )

        return citizen | (qualified & (earned_eligibility | time_limited | veteran))
