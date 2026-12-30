from policyengine_us.model_api import *


class medicaid_child_home_care_premium(Variable):
    entity = Person
    value_type = float
    unit = USD
    definition_period = MONTH
    label = "Monthly family premium for child home care Medicaid"
    documentation = (
        "Arkansas uses a fixed annual budget and the applicable rate, rounded "
        "to cents monthly. Report the final family charge in each affected "
        "coverage month for agency adjustments, approved hardship relief or "
        "partial-month refunds. Idaho uses id_katie_beckett_family_premium. "
        "When Idaho's bill is missing, only the obligation is modeled and "
        "the dollar total omits that bill. Record invoices by coverage month "
        "regardless of advance collection."
    )
    reference = (
        "https://humanservices.arkansas.gov/divisions-shared-services/medical-services/healthcare-programs/tefra/tefra-premiums-how-much-will-i-pay/",
        # PDF pages 17-20
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ark-tefra-ext-appvl-07232025.pdf#page=17",
        "https://www.medicaid.gov/medicaid/section-1115-demonstrations/downloads/ark-state-annl-rpt-jan-dec-2024.pdf#page=14",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=59",
        "https://healthandwelfare.idaho.gov/services-programs/medicaid-health/katie-beckett",
    )

    def formula_2026(person, period, parameters):
        required = person("medicaid_child_home_care_premium_required", period)
        if not required.any():
            return 0
        year = period.this_year
        state = person.household("state_code_str", year)
        due = person.filled_array(0.0)
        if (required & (state == "ID")).any():
            assessed = person("id_katie_beckett_family_premium", period)
            due = where(state == "ID", max_(assessed, 0), 0)
        if (required & (state == "AR")).any():
            p = parameters(
                period
            ).gov.hhs.medicaid.eligibility.categories.child_home_care.AR
            income = person("medicaid_child_home_care_premium_income", year)
            rate = person.filled_array(0.0)
            for threshold, pct in zip(p.premium_thresholds, p.premium_rates):
                rate = where(income > threshold, pct, rate)
            # The reported return can include income missing from a source
            # breakdown. The post-deduction budget is a lower bound on gross.
            gross = max_(income, person.family.sum(person("irs_gross_income", year)))
            cap = min_(p.premium_maximum, p.premium_cap_rate * gross)
            annual = min_(income * rate, cap)
            due = where(state == "AR", np.round(annual / MONTHS_IN_YEAR, 2), due)
        return where(required, due, 0)
