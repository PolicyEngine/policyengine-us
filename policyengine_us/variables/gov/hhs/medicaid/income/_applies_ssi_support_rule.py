from policyengine_us.model_api import *


def applies_ssi_support_rule(person, period, own_rule_states):
    """Whether Medicaid leaves support payments out of income as SSI does.

    42 CFR 435.601(b)(2) applies SSI's methods outside the 209(b) states.
    `own_rule_states` names the 209(b) states whose own rule is the same.
    """
    classified = person("medicaid_ssi_recipient_state_classification", period.this_year)
    return (classified != classified.possible_values.SECTION_209B) | np.isin(
        person.household("state_code_str", period), own_rule_states
    )
