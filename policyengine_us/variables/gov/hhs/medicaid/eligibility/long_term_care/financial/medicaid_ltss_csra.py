from policyengine_us.model_api import *


class medicaid_ltss_csra(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS community spouse resource allowance"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    documentation = (
        "Modeled community spouse resource allowance before court or "
        "fair-hearing adjustments. Texas, Delaware, and New Jersey apply "
        "their floor, half of the first-period snapshot, and federal cap "
        "(42 USC 1396r-5(c)(1)(A) and (f)(2); N.J.A.C. 10:71-4.8(a)1, "
        "modeling post-September 30, 1989 institutionalizations; "
        "N.J.A.C. 10:71-4.8(a) excludes stays begun before September 30, "
        "1989). Florida allocates the flat federal maximum regardless of "
        "snapshot (Fla. Admin. Code Ann. R. 65A-1.712(4)(c) and "
        "65A-1.716(5)(c)1). Colorado establishes the CSRA at intake only "
        "as the couple's countable resources up to the federal maximum "
        "(10 CCR 2505-10 § 8.100.7.M.1.a): continuing months preserve the "
        "intake snapshot allowance rather than recalculating from later "
        "community-spouse balances (returning zero if no intake snapshot "
        "is supplied). Washington selects its statutory branch from the "
        "actual year and month in which the most recent continuous "
        "institutionalization began: before October 1989 there is no CSRA "
        "allocation; October 1989 through July 2003 uses the federal "
        "maximum; August 2003 onward uses Washington's floor, half of the "
        "beginning-month snapshot, and federal cap. The historical pre-1989 "
        "resource counting rule is implemented separately in the resource "
        "eligibility screen. The allowance is informational during "
        "continuing eligibility, except where it bounds applicant-held "
        "resources awaiting transfer during an active state transfer window."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2026/26-01_Medicaid_Only_Income_and_Resources_Standards.pdf",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        washington = state == states.WA
        florida = state == states.FL
        colorado = state == states.CO
        floor = select(
            [
                (state == states.TX) | (state == states.NJ),
                state == states.DE,
                washington,
            ],
            [
                p.federal.csra.minimum,
                max_(p.de.csra.state_minimum, p.federal.csra.minimum),
                max_(p.wa.csra.state_minimum, p.federal.csra.minimum),
            ],
            default=0,
        )
        snapshot = where(
            washington,
            person(
                "wa_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization",
                period,
            ),
            person(
                "medicaid_ltss_couple_countable_resources_at_first_institutionalization",
                period,
            ),
        )
        modern = min_(
            max_(snapshot * p.federal.csra.snapshot_share, floor),
            p.federal.csra.maximum,
        )
        is_initial = person(
            "medicaid_ltss_is_initial_eligibility_determination", period
        )
        current_couple_resources = max_(
            person("medicaid_ltss_countable_resources", period)
            + person("medicaid_ltss_community_spouse_countable_resources", period),
            0,
        )
        # 10 CCR 2505-10 § 8.100.7.M.1 establishes Colorado's CSRA at intake
        # only; continuing months retain the intake snapshot rather than
        # recalculating from later community-spouse balances.
        co_intake_resources = where(
            snapshot > 0,
            snapshot,
            where(is_initial, current_couple_resources, 0),
        )
        colorado_allowance = min_(max_(co_intake_resources, 0), p.federal.csra.maximum)
        start_year = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_year", period
        )
        start_month = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_month", period
        )
        onset = start_year * 100 + start_month
        # WAC 182-513-1355(2)(a), (3)(a), and (3)(b). Both statutory
        # boundaries are the first day of the month, so year/month suffices.
        allowance = select(
            [
                washington & (onset < p.wa.csra.maximum_regime_start),
                washington & (onset < p.wa.csra.snapshot_regime_start),
                florida,
                colorado,
            ],
            [0, p.federal.csra.maximum, p.federal.csra.maximum, colorado_allowance],
            default=modern,
        )
        has_spouse = person("medicaid_ltss_has_community_spouse", period)
        supported = (
            (state == states.TX)
            | (state == states.DE)
            | washington
            | (state == states.NJ)
            | florida
            | colorado
        )
        valid_onset = (
            (start_year >= 1)
            & (start_month >= 1)
            & (start_month <= 12)
            & (onset <= period.start.year * 100 + period.start.month)
        )
        return where(has_spouse & supported & (~washington | valid_onset), allowance, 0)
