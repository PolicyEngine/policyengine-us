from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories._ordinary_child import (
    prior_oregon_expansion_child,
)


class or_medicaid_child_continuous_eligible(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.OR
    label = "Protected by Oregon continuous child Medicaid eligibility"
    documentation = (
        "Applies to MAGI Medicaid and Medicaid expansion CHIP children after approval. "
        "Before the end of the sixth birthday month, an explicitly reported "
        "prior Oregon child category and enrollment establish prior "
        "coverage absent a reported interruption. Older children need a "
        "certification date. Report monthly decisions for multiple changes."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0135",
        "https://www.oregon.gov/oha/HSD/OHP/Pages/Continuous-Eligibility.aspx",
        "https://www.law.cornell.edu/regulations/oregon/Or-Admin-Code-SS-410-200-0410",
        # Oregon Medicaid state plan, PDF page 11.
        "https://www.medicaid.gov/medicaid/spa/downloads/OR-24-0006.pdf#page=11",
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        month = period.start.month
        p = parameters(period).gov.states["or"].oha.medicaid
        birthday_age = p.child_continuous_eligibility_age
        duration = p.child_continuous_eligibility_months
        age = person("monthly_age", period)
        birthday = person("or_medicaid_child_sixth_birthday_month", year)
        young = (age < birthday_age) | (
            (age == birthday_age) & (birthday >= month) & (birthday <= MONTHS_IN_YEAR)
        )
        protected = person.filled_array(False)
        # Process events in order so that a subsequent approval can start
        # a fresh period after a move or another reason for early closure.
        lookback = max(birthday_age, int(np.ceil(duration / MONTHS_IN_YEAR)))
        for offset in range(lookback, -1, -1):
            when = year.offset(-offset)
            through = MONTHS_IN_YEAR if offset else month
            if offset and any(
                has_input_for_period(person.simulation, field, when)
                for field in (
                    "state_code",
                    "state_code_str",
                    "state_name",
                    "state_fips",
                )
            ):
                resident = person.household("state_code_str", when) == "OR"
            else:
                resident = person.filled_array(True)
            start = person("or_medicaid_child_certification_month", when)
            end = person("or_medicaid_child_termination_month", when)
            approved = (start > 0) & (start <= through)
            elapsed = MONTHS_IN_YEAR * offset + month - start
            protected |= approved & ((elapsed < duration) | young)
            # Prior enrollment is evidence of coverage, not a new 24-month
            # certification. Never derive it from a simulated prior-year test.
            if (
                offset == 1
                and young.any()
                and all(
                    has_input_for_period(person.simulation, field, when)
                    for field in ("medicaid_category", "medicaid_enrolled")
                )
            ):
                previous = person("medicaid_category", when)
                group = previous.possible_values
                ordinary = (
                    (previous == group.INFANT)
                    | (previous == group.YOUNG_CHILD)
                    | (previous == group.OLDER_CHILD)
                )
                protected |= young & prior_oregon_expansion_child(person, year)
                protected |= (
                    young
                    & ordinary
                    & person("medicaid_enrolled", when)
                    & (person.household("state_code_str", when) == "OR")
                )
            terminated = (end > 0) & (end <= through) & ~(approved & (start > end))
            protected &= resident & ~terminated
        child = (
            person("is_infant_for_medicaid_nfc", year)
            | person("is_young_child_for_medicaid_nfc", year)
            | person("is_older_child_for_medicaid_nfc", year)
        )
        return child & protected
