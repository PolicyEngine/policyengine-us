from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.child_buy_in._child_budget import (
    guidelines,
)


class medicaid_child_buy_in_premium(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Monthly Medicaid child disability buy-in premium quote"
    unit = USD
    documentation = (
        "Premium if this pathway is selected. Enter a state-issued bill to "
        "override the schedule, including billed Texas retroactive months. Family "
        "premium aggregation and enrollment are applied separately."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/colorado/10-CCR-2505-10-8.100",
        "https://www.legis.iowa.gov/docs/iac/chapter/441.75.pdf#page=16",
        "https://www.law.cornell.edu/regulations/louisiana/La-Admin-Code-tit-50-SS-III-2303",
        "https://ndlegis.gov/information/acdata/pdf/75-02-02.1.pdf#page=35",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-361-115",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7400-premium-amounts",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/n-7300-premium-due-dates",
    )

    def formula_2026(person, period, parameters):
        state = person.household("state_code_str", period.this_year)
        eligible = person("medicaid_child_buy_in_eligible", period)
        if not eligible.any():
            return 0
        p = parameters(period).gov.hhs.medicaid.eligibility.categories.child_buy_in
        size = person("medicaid_child_buy_in_family_size", period)
        insured = person("medicaid_child_buy_in_insured", period)
        credit = max_(person("medicaid_child_buy_in_insurance_offset", period), 0)
        due = person.filled_array(0.0)
        if ((state == "ND") & eligible).any():
            gross = person("medicaid_child_buy_in_gross_income", period)
            due = where(state == "ND", max_(gross * p.ND.premium_rate - credit, 0), due)
        # Iowa's MKSN rule imposes no separate state premium.
        for code in ("CO", "LA", "TX"):
            if not ((state == code) & eligible).any():
                continue
            schedule = p[code]
            fpl = guidelines(size, schedule, period, parameters)
            income = person(
                "medicaid_child_buy_in_gross_income"
                if code == "TX"
                else "medicaid_child_buy_in_income",
                period,
            )
            amount = 0
            for i, threshold in enumerate(schedule.premium_thresholds):
                band = schedule.premium_amounts[i]
                if code == "LA":
                    band = where(insured, schedule.insured_amounts[i], band)
                elif code == "TX":
                    large = size >= schedule.large_family
                    full = where(large, schedule.large_amounts[i], band)
                    reduced = where(
                        large, schedule.large_hipp_amounts[i], schedule.hipp_amounts[i]
                    )
                    hipp = person("medicaid_child_buy_in_hipp", period)
                    band = where(insured, where(hipp, reduced, 0), full)
                amount = where(income > threshold * fpl, band, amount)
            if code == "CO":
                amount = max_(amount - credit, 0)
            determined = person(
                "medicaid_child_buy_in_determination_month", period.this_year
            )
            due = where(
                (state == code) & (period.start.month > determined), amount, due
            )
        room = person("medicaid_child_buy_in_cost_share_remaining", period)
        due = where(room >= 0, min_(due, room), due)
        exempt = person("medicaid_child_buy_in_premium_exempt", period)
        return where(eligible & ~exempt, due, 0)
