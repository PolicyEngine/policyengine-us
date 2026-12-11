from policyengine_us.model_api import *


class co_chp(Variable):
    value_type = float
    entity = Person
    label = "Colorado Child Health Plan Plus expense savings"
    definition_period = YEAR
    reference = (
        "https://hcpf.colorado.gov/sites/hcpf/files/CHP%2024-02-23-A%20PRR%20-%20May%202025.pdf#page=16",
    )
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        saving = 0
        income_level = person("medicaid_income_level", period)
        is_pregnant = person("is_pregnant", period)
        p = parameters(period).gov.states.co.hcpf.chp
        # 10 CCR 2505-3 § 330.4 exempts Prenatal Care Program clients.
        pregnancy_exemption = is_pregnant & (income_level <= p.income_limit)
        elements = p.expenses
        for element in elements:
            scheduled_copay = p.copays[element].calc(income_level)
            # Multiplying an infinite scheduled copay by zero yields NaN.
            copay = where(pregnancy_exemption, 0, scheduled_copay)
            expense = person(element + "_expense", period)
            saving += max_(0, expense - copay)
        return saving
