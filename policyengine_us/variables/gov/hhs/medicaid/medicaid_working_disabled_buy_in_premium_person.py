from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_budget import (
    spouse_info,
    spouse_value,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_premium import (
    quote as worker_quote,
)


class medicaid_working_disabled_buy_in_premium_person(Variable):
    value_type = float
    entity = Person
    label = "Monthly working disabled Buy-In premium paid per person"
    unit = USD
    definition_period = MONTH
    documentation = (
        "State premium variables give the quote. Only the selected Buy-In "
        "route generates a household charge. Report premiums by coverage "
        "month, including any retroactive months purchased."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-360-117",
        "https://www.dhcs.ca.gov/services/working-disabled-program/",
        "https://www.law.cornell.edu/regulations/illinois/Ill-Admin-Code-tit-89-SS-120.510",
        "https://medicaid.ms.gov/wp-content/uploads/2025/12/Title-23-Part-105-FCC-Budgeting-Chapters-Effective-12.01.25.pdf#page=12",
    )

    def formula(person, period, parameters):
        quote = add(
            person,
            period,
            [
                "ca_wdp_premium",
                "il_hbwd_premium",
                "ms_wd_premium",
                "tx_mbi_premium",
                "medicaid_worker_buy_in_premium",
                "medicaid_worker_buy_in_fee",
            ],
        )
        state = person.household("state_code_str", period.this_year)
        joint = np.isin(state, ["IN", "ME", "UT", "MT", "MN"]) & person(
            "medicaid_worker_buy_in_eligible", period
        )
        if not (quote.any() or joint.any()):
            return quote
        category = person("medicaid_category_monthly", period)
        enrolled = person("medicaid_enrolled", period.this_year)
        buy_in = category == category.possible_values.WORKING_DISABLED_BUY_IN
        purchased = person("medicaid_covered_in_month_if_enrolled", period)
        eligible = person("is_working_disabled_buy_in_for_medicaid_monthly", period)
        active = enrolled & buy_in & purchased & eligible
        if (joint & active).any() and not has_input_for_period(
            person.simulation, "medicaid_worker_buy_in_premium", period
        ):
            # A spouse declining the offer cannot select the couple invoice.
            # Keep the assessed quote unless a spouse included in that
            # quote is missing from the actual purchase.
            spouse, _ = spouse_info(person, period.this_year)
            reprice = joint & active & (spouse_value(joint & ~active, spouse) > 0)
            if reprice.any():
                current = worker_quote(person, period, parameters, participants=active)
                quote = where(reprice, current, quote)
        return where(active, quote, 0)
