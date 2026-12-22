from policyengine_us.model_api import *


class ar_capped_retirement_or_disability_benefits_exemption_person(Variable):
    value_type = float
    entity = Person
    label = "Arkansas capped individual retirement or disability benefits exemption"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2017R/Public/ACT141.pdf#page=4",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2023R/Public/ACT358.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2024_AR1000F_and_AR1000NR_Instructions.pdf#page=13",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=13",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        eligible_pension_income = person(
            "ar_retirement_or_disability_benefits_exemption_person", period
        )
        military_retirement_exemption = person(
            "ar_military_retirement_income_person", period
        )
        claims_exemption = person(
            "ar_claims_retirement_or_disability_benefits_exemption_person",
            period,
        )
        if p.military_retirement_fully_exempt:
            if p.military_retirement_allows_remaining_cap:
                # From 2023 (Act 358 of 2023), claiming the military retirement
                # exemption fully exempts military retirement and allows any
                # unused portion of the $6,000 cap for non-military retirement;
                # waiving military retirement preserves the full civilian-only
                # $6,000 election (A.C.A. § 26-51-307(f)).
                claims_mil_ret = person(
                    "ar_claims_military_retirement_exemption_person", period
                )
                eff_mil_ret = where(claims_mil_ret, military_retirement_exemption, 0)
                remaining_cap = max_(p.cap - eff_mil_ret, 0)
                pension_exempt = where(
                    claims_exemption,
                    min_(eligible_pension_income, remaining_cap),
                    0,
                )
                return eff_mil_ret + pension_exempt
            # For 2018-2022 (Act 141 of 2017, A.C.A. § 26-51-307(f)), a
            # taxpayer could not combine the full military retirement exemption
            # with the $6,000 civilian retirement exemption, but could elect
            # civilian only, military only, or waive both (e.g., to qualify
            # for the Low Income Tax Tables under § 26-51-301(h)).
            claims_mil_ret = person(
                "ar_claims_military_retirement_exemption_person", period
            )
            civilian_exempt = min_(eligible_pension_income, p.cap)
            mil_exempt = where(claims_mil_ret, military_retirement_exemption, 0)
            return where(
                claims_exemption,
                civilian_exempt,
                mil_exempt,
            )
        # Before 2018, military retirement was reported with employment-related
        # pensions and shared the same $6,000 exemption.
        return where(
            claims_exemption,
            min_(eligible_pension_income + military_retirement_exemption, p.cap),
            0,
        )
