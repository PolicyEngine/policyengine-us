from policyengine_us.model_api import *


class medicaid_worker_buy_in_social_security_cola(Variable):
    entity = Person
    value_type = float
    unit = USD
    label = (
        "Monthly Social Security cost-of-living increase for Medicaid worker coverage"
    )
    definition_period = MONTH
    documentation = (
        "Report the monthly Title II increase, including zero for a new "
        "beneficiary. In Iowa, Minnesota and Wisconsin the default estimates it from "
        "the current benefit and the Social Security COLA first paid in January, "
        "assuming a full year of unchanged benefits apart from the COLA. "
        "If entering worker unearned income directly, report the amount "
        "after any applicable eligibility disregard in Iowa or Minnesota. "
        "Report gross unearned income before COLA in Wisconsin."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=14",
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057#stat.256B.057.9",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/15/15.3.htm#15.3.35",
        "https://www.ssa.gov/OACT/COLA/colaseries.html",
    )

    def formula(person, period, parameters):
        state = person.household("state_code_str", period.this_year)
        applies = np.isin(state, ["IA", "MN", "WI"])
        if not applies.any():
            return 0
        previous = period.this_year.first_month.offset(-1)
        rate = parameters(previous).gov.ssa.cola_history.rate
        current = max_(person("social_security", period), 0)
        return where(applies, current * rate / (1 + rate), 0)
