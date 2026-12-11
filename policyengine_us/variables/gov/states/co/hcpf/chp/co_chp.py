from policyengine_us.model_api import *


class co_chp(Variable):
    value_type = float
    entity = Person
    label = "Colorado Child Health Plan Plus expense savings"
    definition_period = YEAR
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        saving = 0
        income_level = person("medicaid_income_level", period)
        is_pregnant = person("is_pregnant", period)
        schedule = person("co_chp_copay_schedule", period)
        p = parameters(period).gov.states.co.hcpf.chp
        plan_limits = p.copays.managed_care_limit[schedule]
        elements = p.expenses
        for element in elements:
            state_copay = p.copays[element].calc(income_level)
            # HCPF CHP+ contract 23-176731A5, section 11.10.1, authorizes
            # copays up to the statewide schedule, not mandatory charges.
            # Preserve the program's upper income limit. A member within
            # the eligibility disregard can still have a plan-specific
            # copay even above the last finite statewide bracket.
            plan_copay = min_(state_copay, plan_limits[element])
            copay = where(
                income_level <= p.income_limit,
                where(is_pregnant & np.isfinite(plan_copay), 0, plan_copay),
                np.inf,
            )
            expense = person(element + "_expense", period)
            saving += max_(0, expense - copay)
        return saving
