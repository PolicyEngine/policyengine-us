from policyengine_us.model_api import *


class medicaid_pregnancy_group_at_delivery(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid pregnancy-group coverage at the end of the pregnancy"
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396a#e_5",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=2",
    )
    documentation = "Use the current pregnancy episode only. Enter true for verified pregnancy-group Medicaid and continued residence, with no intervening termination. Exclude CHIP, presumptive eligibility alone and other Medicaid groups. For January assessments only, a reported previous-year pregnancy category and enrollment in the same state are a proxy for the prior award. Override the proxy for a different episode, a move or a termination."

    def formula(person, period, parameters):
        # Never infer past entitlement by recursively running the model.
        prior = period.last_year
        for variable in ("medicaid_category", "medicaid_enrolled", "state_code"):
            if not has_input_for_period(person.simulation, variable, prior):
                return False
        if not has_input_for_period(person.simulation, "state_code", period):
            return False
        days = person("count_days_postpartum", period)
        previous = person("medicaid_category", prior)
        same_state = person.household("state_code", prior) == person.household(
            "state_code", period
        )
        in_prior_year = (days > 0) & (
            days <= (period.start.date - prior.start.date).days
        )
        if has_input_for_period(
            person.simulation, "medicaid_pregnancy_end_date", period
        ):
            ended = person("medicaid_pregnancy_end_date", period)
            in_prior_year = where(
                ended != np.datetime64("1970-01-01"),
                (ended >= np.datetime64(prior.start.date))
                & (ended < np.datetime64(period.start.date)),
                in_prior_year,
            )
        return (
            in_prior_year
            & same_state
            & (previous == previous.possible_values.PREGNANT)
            & person("medicaid_enrolled", prior)
        )
