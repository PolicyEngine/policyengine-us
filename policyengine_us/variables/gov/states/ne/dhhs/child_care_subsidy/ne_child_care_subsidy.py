from policyengine_us.model_api import *
from policyengine_us.tools.ne_child_care_inputs import (
    ATTENDANCE_INPUT,
    CHARGE_INPUT,
    reported_child_care_input,
)
from policyengine_us.variables.gov.states.ne.dhhs.child_care_subsidy.rates.ne_child_care_subsidy_provider_type import (
    NEChildCareSubsidyProviderType,
)


class ne_child_care_subsidy(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Nebraska Child Care Subsidy"
    definition_period = MONTH
    reference = (
        "https://dhhs.ne.gov/Documents/CC-Subsidy-Provider-Booklet.pdf#page=28",
        "https://dhhs.ne.gov/Child%20Care%20Documents/ACF-118%20CCDF%20FFY%202025-2027%20For%20Nebraska%20-%20APPROVED.pdf#page=52",
        # PDF pages 3, 9-10, 21-23
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=3",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=9",
    )
    defined_for = "ne_child_care_subsidy_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        person = spm_unit.members
        # 392 NAC 1-001.04 and 2-004(E) limit child care to children within
        # the program's age limit, so the state pays nothing toward the bill
        # share of any other member, such as a teenager without a special need.
        eligible_child = person("ne_child_care_subsidy_eligible_child", period)
        charge_reported = reported_child_care_input(
            person, CHARGE_INPUT, period.this_year
        )
        bill_share = where(charge_reported, person(CHARGE_INPUT, period), 0)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        # Include covered-age 18-year-olds in the split of an aggregate bill.
        # Other under-18 members retain their shares even if care is uncovered.
        bill_members = person("is_child", period.this_year) | eligible_child
        remainder = unit_bill - spm_unit.sum(bill_share)
        unshared_bill = where(
            spm_unit.any(charge_reported), max_(remainder, 0), remainder
        )
        split_bill = bill_members & ~charge_reported
        private_charge = bill_share + split_bill * spm_unit.project(
            unshared_bill / max_(spm_unit.sum(split_bill), 1)
        )
        provider = person("ne_child_care_subsidy_provider_type", period)
        if not p.provider_rate_model_in_effect:
            # Use the reported provider category in the expense approximation
            # before the provider-rate matrix takes effect.
            covered = eligible_child & (provider != NEChildCareSubsidyProviderType.NONE)
            childcare_expenses = spm_unit.sum(private_charge * covered)
            income = spm_unit("ne_child_care_subsidy_countable_income", period)
            fpg = spm_unit("spm_unit_fpg", period)
            fee_applies = income > fpg * p.fpg_fraction.fee_free_limit
            family_fee = where(fee_applies, p.rate * income, 0)
            return max_(childcare_expenses - family_fee, 0)
        # 392 NAC 2-004(H) and 3-001.02(C) also require an approved, enrolled
        # provider for each child the state pays for.
        covered = eligible_child & person(
            "ne_child_care_subsidy_provider_eligible", period
        )
        state_maximum = person("ne_child_care_subsidy_maximum_provider_rate", period)
        # A daily rate of zero from reported attendance still caps payment.
        # Fall back to the bill share when the care schedule is unreported.
        attendance_reported = reported_child_care_input(
            person, ATTENDANCE_INPUT, period.this_year
        )
        daily_provider = (
            provider != NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME
        )
        use_state_maximum = (state_maximum > 0) | (daily_provider & attendance_reported)
        capped_charge = where(
            use_state_maximum,
            min_(state_maximum, private_charge),
            private_charge,
        )
        reimbursement = spm_unit.sum(capped_charge * covered)
        family_fee = spm_unit("ne_child_care_subsidy_family_fee", period)
        return max_(reimbursement - family_fee, 0)
