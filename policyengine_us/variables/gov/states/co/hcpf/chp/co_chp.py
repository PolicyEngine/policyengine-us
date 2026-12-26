from policyengine_us.model_api import *


class co_chp(Variable):
    value_type = float
    entity = Person
    label = "Colorado Child Health Plan Plus expense savings"
    definition_period = YEAR
    reference = (
        # PDF pages 22-25
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12687&fileName=10%20CCR%202505-3#page=22",
        # PDF pages 80, 168
        "https://web.archive.org/web/20260822054644id_/https://hcpf.colorado.gov/sites/hcpf/files/DH_Full%20Contract%20All%20Exhibits%20and%20Rates%202025.pdf#page=80",
        "https://hcpf.colorado.gov/sites/hcpf/files/CHP%2024-02-23-A%20PRR%20-%20May%202025.pdf#page=16",
    )
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        saving = 0
        total_expense = 0
        income_level = person("chip_income_level", period)
        is_pregnant = person("is_pregnant", period)
        schedule = person("co_chp_copay_schedule", period)
        p = parameters(period).gov.states.co.hcpf.chp
        # 10 CCR 2505-3 § 330.4 exempts Prenatal Care Program clients.
        in_income_range = income_level <= p.income_limit
        pregnancy_exemption = is_pregnant & in_income_range
        plan_limits = p.copays.managed_care_limit[schedule]
        elements = p.expenses
        for element in elements:
            state_copay = p.copays[element].calc(income_level)
            # Use the statewide schedule under 10 CCR 2505-3 section 320.1
            # or the member's plan amount if lower (contract 23-176731A5,
            # section 11.10.1).
            plan_copay = min_(state_copay, plan_limits[element])
            # Preserve the program's upper income limit. A member within
            # the eligibility disregard can still have a plan-specific
            # copay even above the last finite statewide bracket.
            scheduled_copay = where(in_income_range, plan_copay, np.inf)
            # Multiplying an infinite scheduled copay by zero yields NaN.
            copay = where(pregnancy_exemption, 0, scheduled_copay)
            expense = person(element + "_expense", period)
            saving += max_(0, expense - copay)
            total_expense += expense
        # Copayments are due per visit and per prescription, by type of drug.
        # A year's expense shows neither, so an entered total comes first.
        copays_charged = person("co_chp_copays_charged", period)
        has_total = in_income_range & (copays_charged >= 0)
        return where(has_total, max_(0, total_expense - copays_charged), saving)
