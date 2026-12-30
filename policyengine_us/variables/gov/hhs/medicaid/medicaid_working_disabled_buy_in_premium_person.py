from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.worker_buy_in._worker_amounts import (
    worker_value,
)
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
        # PDF pages 33-35,42,53
        "https://medicaid.ms.gov/sites/dom/files/Eligibility%20Manual/Chapter%20400%20ABD%20and%20MAGI%20Eligibility%20Criteria%20and%20Budgeting.%20Revised%20July%202025.pdf#page=33",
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
            ],
        )
        premium = worker_value(
            person, period, parameters, "medicaid_worker_buy_in_premium"
        )
        fee = worker_value(person, period, parameters, "medicaid_worker_buy_in_fee")
        quote = quote + premium + fee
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
        entered = person("medicaid_worker_buy_in_premium_entered", period)
        recalculate = joint & active & ~entered
        if recalculate.any() and (
            entered.any()
            or not has_input_for_period(
                person.simulation, "medicaid_worker_buy_in_premium", period
            )
        ):
            # Keep the agency assessment unless an eligible spouse included
            # in that assessment declines coverage. Preserve reported premiums
            # (including zero) and any separately assessed fees.
            spouse, _ = spouse_info(person, period)
            reprice = recalculate & (spouse_value(joint & ~active, spouse) > 0)
            if reprice.any():
                current = worker_quote(person, period, parameters, participants=active)
                quote = where(reprice, current + fee, quote)
        # Mississippi quotes one premium split across eligible spouses.
        # Only those purchasing coverage share the actual bill.
        in_ms = person.household("state_code", period.this_year) == StateCode.MS
        if (active & in_ms).any():
            invoice = person.marital_unit.sum(where(in_ms, quote, 0))
            purchasers = person.marital_unit.sum(active & in_ms)
            quote = where(in_ms, invoice / max_(purchasers, 1), quote)
        return where(active, quote, 0)
