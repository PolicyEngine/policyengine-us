from policyengine_us.model_api import *


class medicaid_worker_part_b_payable(Variable):
    value_type = bool
    entity = Person
    label = "Worker Medicaid can pay the Medicare Part B premium this month"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-407.47#p-407.47(d)",
        "https://uscode.house.gov/us/usc/t42/s1395v/#h",
        "https://secure.ssa.gov/poms.nsf/lnx/0600815018",
        "https://www.ecfr.gov/current/title-42/section-407.42",
    )
    documentation = "Check immigration, reported denials, the purchased month, and any reported start of a new dual-eligibility spell. The payment calculation separately checks Part A, the agreement and worker program determination. A reported year of enrollment overrides inferred take-up. Do not call calculated enrollment or the monthly category here because some eligibility budgets depend on the net Medicare premium."

    def formula(person, period, parameters):
        year = period.this_year
        sim = person.simulation
        applies = person("takes_up_medicaid_buy_in", period)
        if not applies.any():
            return False
        if has_input_for_period(sim, "is_medicaid_eligible", year):
            applies = applies & person("is_medicaid_eligible", year)
        if not has_input_for_period(sim, "medicaid_enrolled", year):
            # A state-funded benefit alone does not establish a state-plan group.
            applies = applies & person(
                "is_federal_medicaid_immigration_status_eligible", year
            )
        # The separate California/Mississippi programs also run in systems
        # without the national monthly reporting variables.
        variables = sim.tax_benefit_system.variables
        if (
            "medicaid_covered_in_month_if_enrolled" in variables
            and has_input_for_period(
                sim, "medicaid_covered_in_month_if_enrolled", period
            )
        ):
            applies = applies & person("medicaid_covered_in_month_if_enrolled", period)
        if "medicaid_category_monthly" in variables and has_input_for_period(
            sim, "medicaid_category_monthly", period
        ):
            category = person("medicaid_category_monthly", period)
            applies = applies & (
                category == category.possible_values.WORKING_DISABLED_BUY_IN
            )
        if has_input_for_period(sim, "medicaid_worker_part_b_first_dual_date", year):
            p = parameters(period).gov.hhs.medicare.part_b.buy_in
            start = person("medicaid_worker_part_b_first_dual_date", year)
            month = np.datetime64(period.start.date, "M")
            applies = applies & (
                month >= start.astype("datetime64[M]") + int(p.other_group_start_offset)
            )
        return applies
