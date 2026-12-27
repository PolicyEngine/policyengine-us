from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    month_parts,
)
from policyengine_us.variables.gov.states.vt.dcf.ccfap.vt_ccfap_age_group import (
    VTCCFAPAgeGroup,
)


def age_group_on(person, period, parameters, day):
    """The child's age group that day. The groups changed on June 30, 2024."""
    age_months = person("age", period.this_year) * MONTHS_IN_YEAR
    names = np.array([group.name for group in VTCCFAPAgeGroup])

    def group_on(date):
        p = parameters(date).gov.states.vt.dcf.ccfap.age_group
        return names[p.months.calc(age_months).astype(int)]

    # An entered group that isn't the model's own for the month stands.
    age_group = person("vt_ccfap_age_group", period).decode_to_str()
    return where(age_group == group_on(period), group_on(day), age_group)


def weekly_state_rate(person, period, parameters, day):
    """The weekly rate for the child on the rate table in effect that day."""
    p = parameters(day).gov.states.vt.dcf.ccfap.rates
    provider_type = person("vt_ccfap_provider_type", period)
    care_schedule = person("vt_ccfap_care_schedule", period)
    age_group = age_group_on(person, period, parameters, day)
    is_center = provider_type == provider_type.possible_values.LICENSED_CENTER
    center_rate = p.licensed_center[care_schedule][age_group]
    home_rate = p.registered_home[care_schedule][age_group]
    return where(is_center, center_rate, home_rate)


class vt_ccfap_state_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible_child"
    label = "Vermont CCFAP state reimbursement rate per child"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-State-Rates.pdf",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD-Guidance-CCFAP-Capped-Rates.pdf",
    )

    def formula(person, period, parameters):
        rate = 0
        for day, weight in month_parts(period, parameters):
            rate = rate + weight * weekly_state_rate(person, period, parameters, day)
        return rate
