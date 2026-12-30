from policyengine_us.model_api import *


def _reported_month(person, name, year):
    # Approval and closure dates are events. Carrying a July input into
    # the next calendar year would invent another approval or closure.
    if has_input_for_period(person.simulation, name, year):
        return person(name, year)
    return person.filled_array(0)


class medicaid_child_home_care_active(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for child Medicaid at home in this month"
    definition_period = MONTH
    documentation = (
        "Use reported agency decisions or a confirmed award before testing "
        "the current clinical findings and financial budget. A successful "
        "monthly screen does not start a new protected period. Report "
        "individual months directly when the annual facts change."
    )
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.225",
        "https://www.ecfr.gov/current/title-42/section-435.926",
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_12",
        # CMS SHO 25-001, PDF page 24, Q16.
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho25001.pdf#page=24",
        # Rhode Island Katie Beckett Program section 3.5.
        "https://rules.sos.ri.gov/Regulations/Part/210-50-10-3",
    )

    def formula_2026(person, period, parameters):
        year = period.this_year
        month = period.start.month
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_home_care
        state = person.household("state_code_str", year)
        child = np.isin(state, p.states) & (person("age", year) < p.age_limit)
        if not child.any():
            return False
        # Read only directly supplied decisions. Simulated monthly categories
        # already depend on this determination through the annual category.
        if has_input_for_period(person.simulation, "medicaid_category_monthly", period):
            decision = person("medicaid_category_monthly", period)
            return child & (decision == decision.possible_values.CHILD_HOME_CARE)

        approval = "medicaid_child_home_care_effective_month"
        closure = "medicaid_child_home_care_termination_month"
        start = _reported_month(person, approval, year)
        end = _reported_month(person, closure, year)
        prior = _reported_month(person, approval, year.last_year)
        previous_end = _reported_month(person, closure, year.last_year)
        # A July start protects through June, unless an exception applies.
        carry = (prior > month) & (prior <= MONTHS_IN_YEAR) & (previous_end < prior)
        if carry.any() and any(
            has_input_for_period(person.simulation, name, year.last_year)
            for name in ("state_code", "state_code_str", "state_name", "state_fips")
        ):
            carry &= state == person.household("state_code_str", year.last_year)
        current = (start > 0) & (start <= month)
        terminated = (end > 0) & (end <= month) & ~(current & (start > end))
        protected = carry | current
        # Undated annual overrides retain the general full-year convention.
        undated = (start == 0) & (prior == 0)
        if has_input_for_period(person.simulation, "medicaid_category", year):
            annual = person("medicaid_category", year)
            protected |= undated & (annual == annual.possible_values.CHILD_HOME_CARE)
        if has_input_for_period(
            person.simulation, "medicaid_child_home_care_eligible", year
        ):
            protected |= undated & person("medicaid_child_home_care_eligible", year)
        # A reported future approval rules out inferring an earlier start.
        # A prior state review cannot support a new eligibility period.
        review = "medicaid_child_home_care_state_review_met"
        screen = person.filled_array(False)
        if has_input_for_period(person.simulation, review, year):
            screen = (start == 0) & person(review, year)
        if screen.any():
            disabled = person("is_ssi_disabled", year)
            blind = (state == "ID") & person("is_blind", year)
            if has_input_for_period(
                person.simulation, "medicaid_child_home_care_financially_eligible", year
            ):
                financial = person(
                    "medicaid_child_home_care_financially_eligible", year
                )
            else:
                financial = person(
                    "medicaid_child_home_care_financially_eligible_monthly", period
                )
            screen &= (
                (disabled | blind)
                & person("medicaid_child_home_care_level_of_care_met", year)
                & person("medicaid_child_home_care_safe_at_home", year)
                & person("medicaid_child_home_care_cost_effective", year)
                & financial
            )
        return (
            child
            & ~terminated
            & (protected | screen)
            & person("is_federal_medicaid_immigration_status_eligible", year)
        )
