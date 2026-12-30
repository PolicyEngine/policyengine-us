from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.me.dhhs.ssp.me_ssp_eligible import (
    _couple_rate_applies,
)


class me_ssp(Variable):
    value_type = float
    entity = Person
    label = "Maine State Supplemental Income Program"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-11/section-144-332-11-4/",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-11/section-144-332-11-6/",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/144c332-2025-101%20%28AMD%29_0.docx",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/content/assets/144c332-appendices-charts.docx",
        "https://legislature.maine.gov/statutes/22/title22sec3271.html",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/me.html",
    )

    def formula(person, period, parameters):
        regular = where(
            _couple_rate_applies(person, period),
            person("me_ssp_couple", period),
            person("me_ssp_individual", period),
        )
        # The two regular rate variables already test financial eligibility.
        # Part 12 §5 replaces the ordinary payment and has its own start rule.
        allowance = person("me_ssp_spousal_living_allowance", period)
        previous = person("me_ssp_pre_move_payment", period)
        start = np.datetime64(period.start.date, "D")
        delayed = _first_payment_delayed(person, period, start)
        amount = where(
            allowance > 0, allowance, where(delayed & (previous == 0), 0, regular)
        )
        if not np.any(previous > 0):
            return amount

        # Part 11 §6 protects continuing awards, including a reduction to
        # zero. The report date and the mailing date can be different.
        p = parameters(period).gov.states.me.dhhs.ssp
        reported = person("me_ssp_move_report_date", period).astype("datetime64[M]")
        months = (reported - start.astype("datetime64[M]")).astype(int)
        outside_window = (amount > previous) & (months > p.move_retroactive_months)
        notice = person("me_ssp_move_notice_date", period)
        timely = notice + np.timedelta64(int(p.move_notice_days), "D") <= start
        protected = (amount < previous) & ~timely
        return where((previous > 0) & (outside_window | protected), previous, amount)


def _first_payment_delayed(person, period, start):
    # Part 11 §4 names only these arrangements. An omitted date defaults
    # to a past date so continuing awards do not acquire a waiting period.
    category = person("me_ssp_payment_category", period)
    codes = category.possible_values
    application = (
        (category == codes.LIVING_ALONE_OR_WITH_OTHERS)
        | (category == codes.ADULT_FOSTER_HOME)
        | (category == codes.FLAT_RATE_BOARDING_HOME)
    )
    decision = (
        (category == codes.ADULT_FAMILY_CARE_HOME)
        | (category == codes.COST_REIMBURSED_BOARDING_HOME)
        | (category == codes.RESIDENTIAL_CARE_FACILITY)
    )
    return (application & (person("me_ssp_application_date", period) >= start)) | (
        decision & (person("me_ssp_decision_date", period) >= start)
    )
