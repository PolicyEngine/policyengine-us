from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.pa.dhs.ssp._pa_ssp_spouse_is_individual_all_year import (
    pa_ssp_spouse_is_individual_all_year,
)


class is_optional_senior_or_disabled_for_medicaid(Variable):
    value_type = bool
    entity = Person
    label = "Seniors or disabled people not meeting SSI rules"
    documentation = "Whether this person qualifies for Medicaid through the State's optional aged, blind, or disabled pathway (not otherwise SSI-eligible)"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396a/#m",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v",
        "https://www.ecfr.gov/current/title-42/section-435.406#p-435.406(b)",
        "https://www.ecfr.gov/current/title-42/section-440.255#p-440.255(c)",
        "https://www.ecfr.gov/current/title-42/section-435.121",
        "https://www.ecfr.gov/current/title-42/section-435.602#p-435.602(a)(2)(iii)",
        "https://dssmanuals.mo.gov/wp-content/uploads/2022/07/mhabd-appendix-j.pdf#page=1",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0810-000-00/0810-010-00/",
        "https://dssmanuals.mo.gov/mo-healthnet-for-the-aged-blind-and-disabled/0810-000-00/0810-010-00/0810-010-15/",
    )

    def formula(person, period, parameters):
        # Some states cover aged, blind, or disabled people as categorically
        # needy only if they receive SSI, and have no group for those who do not.
        # Emergency Medicaid waives the SSI receipt requirement for noncitizens
        # who fail the Medicaid immigration test (42 U.S.C. 1396b(v)(2)(B);
        # 42 CFR 435.406(b) and 440.255(c)), so they stay in this group.
        state = person.household("state_code_str", period)
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.senior_or_disabled
        immigration_eligible = person("is_medicaid_immigration_status_eligible", period)
        in_covered_group = (
            p.covers_non_ssi_recipients[state].astype(bool) | ~immigration_eligible
        )
        # Arkansas's group (ARSeniors) covers only aged people. A blind or
        # disabled noncitizen who fails the immigration test would get
        # emergency Medicaid through the SSI group instead, so they keep this
        # group only if they meet SSI's income and resource tests. SSI's
        # income test is countable income "not more than" the benefit rate
        # (42 U.S.C. 1382(a)(1)(A)); January's rate stands for the year.
        meets_ssi_income_test = person(
            "ssi_countable_income", period
        ) / MONTHS_IN_YEAR <= person("ssi_amount_if_eligible", period.first_month)
        meets_ssi_resource_test = person("meets_ssi_resource_test", period.first_month)
        state_covers = p.covers_blind_or_disabled[state].astype(bool)
        on_exception_path = (
            ~state_covers
            & ~immigration_eligible
            & meets_ssi_income_test
            & meets_ssi_resource_test
        )
        is_senior_or_disabled = where(
            state_covers | on_exception_path,
            person("is_ssi_aged_blind_disabled", period),
            person("is_ssi_aged", period),
        )
        # A 209(b) state with no medically needy program for aged, blind and
        # disabled people must let them deduct incurred medical expenses to
        # reach its income standard, whether or not they receive SSI
        # (42 CFR 435.121(e)(4)). Only Missouri fits this description; MHABD
        # Appendix J publishes its spend down standards.
        # NOTE: The model tests annual expenses. Missouri tests monthly, with
        # three-month carryover (MHABD 0810.010.15) and a pay-in option (MHABD
        # 0810.010.00) that the model does not represent.
        classified = person("medicaid_ssi_recipient_state_classification", period)
        must_allow_spend_down = (
            classified == classified.possible_values.SECTION_209B
        ) & ~person("is_in_medicaid_medically_needy_category", period)
        # People on the SSI-group exception path pass with its income test:
        # for a couple, the SSI couple rate is above 80% of the poverty
        # guideline for two. This holds for aged people too, since 42 U.S.C.
        # 1396b(v)(2)(B) waives only the receipt of SSI.
        income_eligible = (
            on_exception_path
            | person("is_optional_senior_or_disabled_income_eligible", period)
            | (
                must_allow_spend_down
                & person("is_209b_ssi_recipient_income_eligible_for_medicaid", period)
            )
        )
        asset_eligible = person("is_optional_senior_or_disabled_asset_eligible", period)
        # From the month after a Pennsylvania couple stops living together
        # because of a care home, each spouse is tested as one person (42 CFR
        # 435.602(a)(2)(iii)). The couple test stays for the months before.
        individual_all_year = pa_ssp_spouse_is_individual_all_year(person, period)
        within_limits = (
            income_eligible & asset_eligible & ~individual_all_year
        ) | any_month(person, period, ["is_pa_spouse_eligible_for_healthy_horizons"])
        return in_covered_group & is_senior_or_disabled & within_limits
