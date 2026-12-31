from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_engaged_in_sga import (
    earnings_exceed_ssi_sga,
)


class keeps_medicaid_under_section_1619(Variable):
    value_type = bool
    entity = Person
    label = "Keeps Medicaid this month through section 1619 status"
    definition_period = MONTH
    documentation = (
        "Section 1619(b) status counts as receiving SSI for Medicaid. A "
        "Section 209(b) state keeps covering a person in section 1619(a) or "
        "1619(b) status who was eligible for Medicaid in the month before "
        "first qualifying under section 1619, even if they fail the state's "
        "own criteria. Take-up is not tested here."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382h/#b",
        "https://www.ecfr.gov/current/title-42/section-435.120#p-435.120(c)",
        "https://www.ecfr.gov/current/title-42/section-435.121#p-435.121(b)",
        "https://secure.ssa.gov/poms.nsf/lnx/0502302010",
    )

    def formula(person, period, parameters):
        year = period.this_year
        state = person.household("state_code_str", year)
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.ssi_recipient
        classified = person("medicaid_ssi_recipient_state_classification", year)
        states = classified.possible_values
        ssi_state = p.is_covered[state].astype(bool) & (
            (classified == states.SECTION_1634) | (classified == states.SSI_CRITERIA)
        )
        section_209b_state = (classified == states.SECTION_209B) & person(
            "was_medicaid_eligible_before_section_1619", period
        )
        section_1619b = person("medicaid_ltss_has_section_1619b_ssi_status", period)
        # Section 1619(a) pays cash SSI while the disability continues. Age or
        # blindness alone neither establishes nor cancels it. The earnings
        # screen uses the year's average monthly earnings.
        section_1619a = (
            ((person("ssi", period) > 0) | person("receives_ssi", period))
            & person("meets_ssi_disability_criteria", year)
            & person("ssi_section_1619a_continuing_recipient", year)
            & earnings_exceed_ssi_sga(person, year, parameters)
        )
        return (ssi_state & section_1619b) | (
            section_209b_state & (section_1619a | section_1619b)
        )
