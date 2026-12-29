from policyengine_core.periods import instant

from policyengine_us.model_api import *


class is_snap_abawd_exempt(Variable):
    value_type = bool
    entity = Person
    label = "Person is exempt from the SNAP ABAWD time limit"
    definition_period = MONTH
    documentation = (
        "Whether the person is exempt from the Able-Bodied Adult Without "
        "Dependents (ABAWD) time limit under 7 U.S.C. 2015(o)(3) and 7 CFR "
        "273.24, independent of whether they are currently meeting the work "
        "requirement. This is the exemption ('subject-to') test only: a person "
        "who is NOT exempt is subject to the ABAWD requirement even if they "
        "comply with it. meets_snap_abawd_work_requirements adds the "
        "work-activity compliance test on top of this exemption set; the "
        "Medicaid community engagement pass-through uses the negation of this "
        "variable to capture people subject only to the ABAWD requirement "
        "(e.g. post-HR1 adults aged 60-65, who are exempt from the general "
        "SNAP work requirement but subject to the ABAWD time limit)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/7/273.24",
        "https://www.law.cornell.edu/uscode/text/7/2015#o",
        # PDF pages 28-29: categories and September 2023 application date;
        # page 29 also has the October 1, 2030 sunset in section 311(b)(2).
        "https://www.congress.gov/118/plaws/publ5/PLAW-118publ5.pdf#page=28",
        "https://www.congress.gov/119/plaws/publ21/PLAW-119publ21.pdf#page=11",
    )

    def formula(person, period, parameters):
        hr1_in_effect = person("is_snap_abawd_hr1_in_effect", period)
        p = parameters(period).gov.usda.snap.work_requirements.abawd
        # (A) Age — 7 U.S.C. 2015(o)(3)(A).
        # Keep the final FRA age threshold for states that adopt HR1 later.
        fra_age_date = min(period.start, instant("2025-07-03"))
        fra_age_threshold = parameters(
            fra_age_date
        ).gov.usda.snap.work_requirements.abawd.age_threshold
        age = person("age_in_month", period)
        # fra_exemptions_apply turns off at the October 1, 2030 sunset, so
        # the pre-HR1 branch returns to the pre-FRA age bracket then.
        pre_hr1_age_exempt = where(
            p.fra_exemptions_apply,
            fra_age_threshold.exempted.calc(age),
            p.age_threshold.pre_fra_common_exempted.calc(age),
        )
        working_age_exempt = where(
            hr1_in_effect,
            p.age_threshold.exempted.calc(age),
            pre_hr1_age_exempt,
        )
        # (B) Disability — 7 U.S.C. 2015(o)(3)(B); 7 CFR 273.24(c)(2) treats
        # receipt of government or private disability benefits as unfitness
        # for employment, so the USDA receipt-based definition also exempts.
        is_disabled = person("is_disabled", period) | person(
            "is_usda_disabled", period.this_year
        )
        # (D) Work registration exempt (non-age) — 7 U.S.C. 2015(o)(3)(D),
        # including the 7 CFR 273.7(b)(1)(vii) exemption for people working
        # 30 or more hours weekly or earning the minimum-wage equivalent.
        work_reg_exempt = person("is_snap_work_registration_exempt_non_age", period)
        # (E) Pregnant — 7 U.S.C. 2015(o)(3)(E)
        is_pregnant = person("is_pregnant", period)
        # (F)-(G) Indian, Urban Indian, or California Indian.
        is_indian_exempt = person("is_snap_abawd_indian_exempt", period)
        # State discretionary exemption — 7 U.S.C. 2015(o)(6).
        is_discretionary_exempt = person("is_snap_abawd_discretionary_exempt", period)
        # Area waiver — 7 U.S.C. 2015(o)(4), 7 CFR 273.24(f).
        in_waived_area = person("is_in_snap_abawd_waived_area", period)
        exempt_base = (
            working_age_exempt
            | is_disabled
            | work_reg_exempt
            | is_pregnant
            | is_discretionary_exempt
            | in_waived_area
        )
        # FRA categories apply from September 2023 until HR1 adoption. P.L.
        # 118-5 section 311(b)(2) and 7 CFR 273.24(c)(10) end them on
        # October 1, 2030. P.L. 119-21 replaced 7 U.S.C. 2015(o)(3) with no
        # sunset, so only the pre-HR1 branch (a counterfactual without HR1)
        # reaches that date.
        is_homeless = person.household("is_homeless", period)
        is_veteran = person("is_veteran", period)
        # 7 CFR 273.24(c)(9): aged 24 or younger and in foster care under
        # State responsibility on their 18th birthday (added by the Fiscal
        # Responsibility Act of 2023, removed by P.L. 119-21).
        was_in_foster_care = person("was_in_foster_care", period)
        # Use the pre-HR1 foster care age limit for FRA and good-faith exemptions.
        p_pre = parameters("2025-06-01").gov.usda.snap.work_requirements.abawd
        former_foster_youth = was_in_foster_care & (
            age <= p_pre.age_threshold.former_foster_care
        )
        post_hr1_exempt = exempt_base | is_indian_exempt
        fra_exempt = p.fra_exemptions_apply & (
            is_homeless | is_veteran | former_foster_youth
        )
        pre_hr1_exempt = exempt_base | fra_exempt
        # Good-faith-effort exemption window — 7 U.S.C. 2015(o)(7). A
        # noncontiguous State that has adopted HR1 may temporarily retain a
        # specified set of pre-HR1 exceptions on top of the post-HR1 set.
        in_good_faith_window = person(
            "is_snap_abawd_in_good_faith_exemption_window", period
        )
        retained = p.good_faith_exemption
        retained_age_exempt = (age >= retained.retained_age_minimum) & (
            age < retained.retained_age_upper_bound
        )
        window_exempt = (
            post_hr1_exempt
            | retained_age_exempt
            | is_homeless
            | is_veteran
            | former_foster_youth
        )
        return where(
            hr1_in_effect,
            where(in_good_faith_window, window_exempt, post_hr1_exempt),
            pre_hr1_exempt,
        )
