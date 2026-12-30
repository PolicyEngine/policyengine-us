from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    schedules,
)


class medicaid_worker_buy_in_work_extension_applies(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    label = "An approved Medicaid worker buy-in interruption covers this month"
    documentation = (
        "Only a state-approved month can waive work. Report the actual months "
        "authorized under day-based rules and any renewal in New Hampshire. "
        "Washington and West Virginia cannot extend past the current award."
    )
    reference = (
        "https://www.revisor.mn.gov/statutes/2026/cite/256B.057#stat.256B.057.9",
        "https://hcopub.dhs.state.mn.us/epm/2_3_5_1_3.htm",
        "https://www.emhandbooks.wisconsin.gov/meh-ebd/policy_files/26/26.3.htm",
        "https://health.wyo.gov/wp-content/uploads/2024/04/DOH-Medicaid-Chapter-18.pdf#page=16",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://codes.findlaw.com/in/title-12-human-services/in-code-sect-12-15-41-6/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-9-5",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://legislature.mi.gov/documents/2013-2014/publicact/pdf/2014-PA-0518.pdf#page=2",
    )
    defined_for = "medicaid_worker_buy_in_work_extension"

    def formula(person, period, parameters):
        states = person.household("state_code_str", period.this_year)
        # The remaining states use the duration in their own schedules.
        # Illinois measures days. Wisconsin has several approved exceptions,
        # and Wyoming requires evidence of a temporary medical absence.
        allowed = np.isin(states, ["IL", "WI", "WY"])
        start = person("medicaid_worker_buy_in_work_extension_start_date", period)
        if (states == "MN").any():
            spell = person("mn_medicaid_worker_interruption_start_date", period)
            start = np.where(
                (states == "MN") & (spell != np.datetime64(date.min)), spell, start
            )
        reported = start != np.datetime64(date.min)
        current = np.datetime64(period.start.date, "M")
        elapsed = (current - start.astype("datetime64[M]")).astype(int)
        for code, mask, p in schedules(person, period, parameters):
            if "work_extension_months" not in p:
                continue
            within = ~reported | (elapsed < p.work_extension_months)
            if code == "MN":
                # § 256B.057 subd. 9(b) qualifies ongoing benefit recipients
                # independently of the four-month unpaid extension in (c).
                reason = person("mn_medicaid_worker_interruption_reason", period)
                reasons = reason.possible_values
                benefits = (reason == reasons.UNEMPLOYMENT_INSURANCE) | (
                    reason == reasons.PAID_LEAVE
                )
                applied = person("mn_medicaid_worker_application_date", period)
                after_application = current > applied.astype("datetime64[M]")
                enrolled = ~person("medicaid_worker_buy_in_initial_month", period)
                unpaid = (
                    worker_value(
                        person, period, parameters, "medicaid_worker_buy_in_earnings"
                    )
                    <= 0
                )
                ordinary = (reason == reasons.APPROVED_LEAVE) & unpaid & within
                within = after_application & enrolled & (ordinary | benefits)
            if code == "MD":
                # COMAR 10.09.41.07A(6) counts months used across spells.
                # The current approval is the last of the twelve months.
                prior = sum(
                    person("medicaid_worker_buy_in_work_extension", period.offset(-i))
                    for i in range(1, MONTHS_IN_YEAR)
                )
                within = prior < p.work_extension_months
            if code in ("WV", "WA"):
                end = person("medicaid_worker_buy_in_certification_end_date", period)
                within &= (end == np.datetime64(date.min)) | (
                    current <= end.astype("datetime64[M]")
                )
            if code in ("NH", "OH"):
                # MEAD and MBIWD only. MOAD and WorkAbility require work.
                within &= person("monthly_age", period) < p.senior_age
            allowed |= mask & within
        return allowed & (~reported | (elapsed >= 0))
