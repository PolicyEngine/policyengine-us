from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_engaged_in_sga import (
    earnings_exceed_ssi_sga,
)


class medicaid_section_1619_months(Variable):
    value_type = int
    entity = Person
    label = "Months of Medicaid in a year with section 1619 status"
    definition_period = YEAR
    unit = "month"
    documentation = (
        "Section 1619(b) status counts as receiving SSI only in the months of "
        "that status, so these months and any SSI payment months count. In a "
        "Section 209(b) state, a month of section 1619(a) or 1619(b) status "
        "counts when the person is reported eligible for Medicaid in the "
        "month before first qualifying under section 1619. Zero without "
        "section 1619 status in the year."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1382h/#b",
        "https://www.ecfr.gov/current/title-42/section-435.120#p-435.120(c)",
        "https://www.ecfr.gov/current/title-42/section-435.121#p-435.121(b)",
        "https://secure.ssa.gov/poms.nsf/lnx/0502302010",
    )

    def formula_2015(person, period, parameters):
        state = person.household("state_code_str", period)
        categories = parameters(period).gov.hhs.medicaid.eligibility.categories
        classified = person("medicaid_ssi_recipient_state_classification", period)
        classifications = classified.possible_values
        # 42 U.S.C. 1382h(b)(1) and 42 CFR 435.120(c): a person in section
        # 1619(b) status is considered to be receiving SSI for Medicaid.
        ssi_state = categories.ssi_recipient.is_covered[state].astype(bool) & (
            (classified == classifications.SECTION_1634)
            | (classified == classifications.SSI_CRITERIA)
        )
        # 42 U.S.C. 1382h(b)(3) and 42 CFR 435.121(b)(1) and (b)(3): a
        # Section 209(b) state keeps covering a person in section 1619(a) or
        # 1619(b) status who was eligible for Medicaid in the month before
        # first qualifying under section 1619, even if they fail the state's
        # own criteria.
        section_209b_state = classified == classifications.SECTION_209B
        # Section 1619(a) requires continuing disability-based eligibility.
        # Age or blindness alone neither establishes nor cancels it. The SSI
        # earnings screen uses annual average monthly earnings as a proxy.
        section_1619a = (
            person("meets_ssi_disability_criteria", period)
            & person("ssi_section_1619a_continuing_recipient", period)
            & earnings_exceed_ssi_sga(person, period, parameters)
        )
        months = np.zeros(person.count, dtype=int)
        any_section_1619b = np.zeros(person.count, dtype=bool)
        for month in period.get_subperiods(MONTH):
            section_1619b = person("medicaid_ltss_has_section_1619b_ssi_status", month)
            paid = (person("ssi", month) > 0) | person("receives_ssi", month)
            continued = (section_1619b | (paid & section_1619a)) & person(
                "was_medicaid_eligible_before_section_1619", month
            )
            months = months + (
                (ssi_state & (section_1619b | paid)) | (section_209b_state & continued)
            )
            any_section_1619b = any_section_1619b | section_1619b
        # Without section 1619(b) status, SSI payments keep the yearly rule in
        # is_ssi_recipient_for_medicaid.
        return where(section_209b_state | any_section_1619b, months, 0)
