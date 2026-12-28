from policyengine_us.model_api import *


class nm_ccap_eligible_child(Variable):
    value_type = bool
    entity = Person
    label = "Eligible child for New Mexico CCAP"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = (
        "https://www.srca.nm.gov/parts/title08/08.015.0002.html",
        "https://www.srca.nm.gov/parts/title08/08.009.0003.html",
        "https://www.nmececd.org/wp-content/uploads/2025/11/8.9.3_integrated_FULL-TEXT.pdf#page=11",
        "https://prod-rf-lambda.rtssaas.com/PublicFiles/d89c47bd0d70402dba89b03a22bda6d1/b0e207a9-a1a3-412d-9660-0a6e925f6f25/8.9.3.pdf#page=10",
        "https://www.ecfr.gov/current/title-45/section-98.20",
        "https://www.nmlegis.gov/Sessions/26%20Regular/final/SB0241.pdf#page=7",
        "https://www.nmlegis.gov/Sessions/26%20Regular/final/SB0241.pdf#page=14",
    )

    def formula(person, period, parameters):
        # 8.15.2.11.F (8.9.3.11.F from 2022-11-01; 8.9.3.10.F from
        # 2026-09-09): eligible from 6 weeks old through the day before the
        # 13th birthday. The 6-week lower bound is not modeled because we don't
        # track sub-year age granularity at the moment (all children under 1
        # read age == 0), so enforcing it would wrongly exclude every infant.
        # 8.9.3.11.G (formerly 8.15.2.11.G; 8.9.3.10.G from 2026-09-09)
        # extends eligibility for children needing special supervision,
        # including supervision by a court. Its amendment effective 2025-11-04
        # raised the upper age from 18 to 19 (applied from December 2025 in
        # the monthly model, since the dated age parameter resolves at the
        # first of the month). 2026 Laws, Ch. 63, Section 4(B) sets the same
        # under-19 limit in statute from May 20, 2026, and Section 5(G) exempts
        # such a child through age 18 from the slot cap.
        # has_developmental_delay proxies the medical-professional branch.
        p = parameters(period).gov.states.nm.ececd.ccap.eligibility
        age = person("age", period.this_year)
        has_developmental_delay = person("has_developmental_delay", period.this_year)
        under_court_supervision = person("is_under_court_supervision", period.this_year)
        age_eligible = where(
            has_developmental_delay | under_court_supervision,
            age < p.special_needs_child_age_limit,
            age < p.child_age_limit,
        )
        # 8.15.2.11.E (8.9.3.11.E from 2022-11-01): before Universal Child
        # Care, a child must be a citizen or qualified immigrant. Under
        # Universal Child Care (from 2025-11-01; 8.9.3.11.E as amended
        # 2025-11-04, then 8.9.3.10.E from 2026-09-09) this bar is removed: a
        # participating child without a federally eligible status is served
        # with state funds, so status only sets the funding source, not
        # eligibility.
        if p.immigration_test_in_effect:
            immigration_eligible = person(
                "is_ccdf_immigration_eligible_child", period.this_year
            )
            return age_eligible & immigration_eligible
        return age_eligible
