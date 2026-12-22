from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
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
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/title-pdfs/Title_392.pdf/180#page=10",
        "https://dhhs.ne.gov/Guidance%20Docs/Title%20392%20-%20Child%20Care%20Subsidy.pdf#page=9",
    )
    defined_for = "ne_child_care_subsidy_eligible"

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.child_care_subsidy
        person = spm_unit.members
        # 392 NAC 1-001.04 and 2-004(E) limit child care to children within
        # the program's age limit, so the state pays nothing toward the bill
        # share of any other member, such as a teenager without a special need.
        age = person("age", period.this_year)
        is_child = person("is_child", period.this_year)
        eligible_child = person("ne_child_care_subsidy_eligible_child", period)
        # An omitted charge is -0.0 and reported free care is 0. With no charges
        # in the simulation, Core returns equal shares of the unit's bill instead.
        charge = person("pre_subsidy_childcare_expenses", period.this_year)
        charge_reported = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period.this_year
        ) & ~np.signbit(charge)
        bill_share = where(charge_reported, charge / MONTHS_IN_YEAR, 0)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        # Split an aggregate bill among the members it can be for: everyone
        # under 18, covered or not, and covered 18-year-olds, less anyone
        # with no provider.
        has_provider = (
            person("ne_child_care_subsidy_provider_type", period)
            != NEChildCareSubsidyProviderType.NONE
        )
        may_have_bill = (is_child | eligible_child) & has_provider
        # 392 NAC 2-004(H) and 3-001.02(C) require an approved, enrolled
        # provider for each child the state pays for. NONE marks a child
        # without one.
        covered = eligible_child & has_provider
        # 392 NAC 2-006 treats a minor parent as the parent, so a parent over
        # the age limit takes no share while the bill can be for a covered
        # child. The inputs identify one through is_parent, a spouse or the
        # lack of any other adult in the unit. Under the last two, a covered
        # minor may be a sibling and keeps a share.
        over_age_limit = age >= p.age_threshold.base + 1
        has_spouse = person.marital_unit.nb_persons() == 2
        other_adults = spm_unit.project(spm_unit.sum(~is_child)) - ~is_child
        in_charge = (has_spouse | (other_adults == 0)) & ~(is_child & eligible_child)
        parent = over_age_limit & (person("is_parent", period.this_year) | in_charge)
        child_with_bill = may_have_bill & ~parent
        bill_members = where(
            spm_unit.project(
                spm_unit.any(child_with_bill & covered & ~charge_reported)
            ),
            child_with_bill,
            may_have_bill,
        )
        remainder = unit_bill - spm_unit.sum(bill_share)
        unshared_bill = where(
            spm_unit.any(charge_reported), max_(remainder, 0), remainder
        )
        split_bill = bill_members & ~charge_reported
        private_charge = bill_share + split_bill * spm_unit.project(
            unshared_bill / max_(spm_unit.sum(split_bill), 1)
        )
        if not p.provider_rate_model_in_effect:
            childcare_expenses = spm_unit.sum(private_charge * covered)
            income = spm_unit("ne_child_care_subsidy_countable_income", period)
            fpg = spm_unit("spm_unit_fpg", period)
            fee_applies = income > fpg * p.fpg_fraction.fee_free_limit
            family_fee = where(fee_applies, p.rate * income, 0)
            return max_(childcare_expenses - family_fee, 0)
        state_maximum = person("ne_child_care_subsidy_maximum_provider_rate", period)
        # When the rate matrix prices nothing for a child (the care
        # schedule is unreported, the general survey and microdata case),
        # the reimbursement falls back to the child's part of the bill.
        capped_charge = where(
            state_maximum > 0,
            min_(state_maximum, private_charge),
            private_charge,
        )
        reimbursement = spm_unit.sum(capped_charge * covered)
        family_fee = spm_unit("ne_child_care_subsidy_family_fee", period)
        return max_(reimbursement - family_fee, 0)
