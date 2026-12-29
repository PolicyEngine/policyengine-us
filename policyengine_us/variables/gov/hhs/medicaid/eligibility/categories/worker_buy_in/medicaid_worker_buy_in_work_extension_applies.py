from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    schedules,
)


class medicaid_worker_buy_in_work_extension_applies(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    label = "An approved Medicaid worker buy-in interruption covers this month"
    documentation = (
        "An approved month waives the work test only where the program "
        "allows continued coverage. In Indiana, Iowa and Michigan, count "
        "elapsed calendar months from the reported first approved month. "
        "Gaps in reported approvals do not restart or pause the period."
    )
    reference = (
        "https://codes.findlaw.com/in/title-12-human-services/in-code-sect-12-15-41-6/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-5",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://legislature.mi.gov/documents/2013-2014/publicact/pdf/2014-PA-0518.pdf#page=2",
    )
    defined_for = "medicaid_worker_buy_in_work_extension"

    def formula(person, period, parameters):
        states = person.household("state_code_str", period.this_year)
        allowed = np.isin(
            states, ["IA", "IN", "KS", "MD", "MI", "MN", "NC", "NV", "OH", "RI", "WA"]
        )
        start = person("medicaid_worker_buy_in_work_extension_start_date", period)
        reported = start != np.datetime64(date.min)
        if not reported.any():
            return allowed

        first_month = start.astype("datetime64[M]")
        elapsed = (np.datetime64(period.start.date, "M") - first_month).astype(int)
        for _, mask, p in schedules(person, period, parameters):
            if "work_extension_months" in p:
                within_limit = (elapsed >= 0) & (elapsed < p.work_extension_months)
                allowed = where(mask & reported, within_limit, allowed)
        return allowed
