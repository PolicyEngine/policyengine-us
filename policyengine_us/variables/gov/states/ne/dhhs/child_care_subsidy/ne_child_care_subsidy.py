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
        is_child = person("is_child", period.this_year)
        eligible_child = person("ne_child_care_subsidy_eligible_child", period)
        # 392 NAC 2-004(H) and 3-001.02(C) require an approved, enrolled
        # provider for each child the state pays for, and 3-004.01(A) pays by
        # attendance. 2-014.01 allows in-home care only under its conditions.
        provider = person("ne_child_care_subsidy_provider_type", period)
        in_care = person("ne_child_care_subsidy_in_care", period)
        in_home = provider == NEChildCareSubsidyProviderType.LICENSE_EXEMPT_IN_HOME
        covered = (
            eligible_child
            & in_care
            & (~in_home | person("ne_child_care_subsidy_in_home_care_allowed", period))
        )
        # An omitted charge is -0.0 and reported free care is 0. With no charges
        # in the simulation, Core returns equal shares of the unit's bill instead.
        charge = person("pre_subsidy_childcare_expenses", period.this_year)
        charge_reported = has_input_for_period(
            person.simulation, "pre_subsidy_childcare_expenses", period.this_year
        ) & ~np.signbit(charge)
        bill_share = where(charge_reported, charge / MONTHS_IN_YEAR, 0)
        unit_bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        # 392 NAC 1-001.04(A) defines child care as care for a child age 12 or
        # younger, unless the child has a special need. So one bill for the
        # unit is for its children within those ages, whatever their
        # immigration status, and never for another teenager.
        in_care_ages = (
            (person("age", period.this_year) < p.age_threshold.base + 1)
            | person("ne_dhhs_has_special_needs", period.this_year)
            | eligible_child
        )
        # An expired age-13 authorization ends payment for that child. Keep
        # their share of the annual bill instead of paying it to a sibling.
        age = person("age", period.this_year)
        at_extension_age = (age >= p.age_threshold.base + 1) & (
            age < p.age_threshold.enrolled + 1
        )
        for month in period.this_year.get_subperiods(MONTH)[: period.start.month - 1]:
            in_care_ages |= at_extension_age & person(
                "ne_child_care_subsidy_eligible_child", month
            )
        shares_bill = is_child & in_care_ages & in_care & ~charge_reported
        # The bill goes to a covered 18-year-old only when no covered child
        # under 18 can take it, since an 18-year-old may be the parent.
        minor_takes_bill = spm_unit.project(spm_unit.any(shares_bill & covered))
        split_bill = shares_bill | (
            covered & ~is_child & ~charge_reported & ~minor_takes_bill
        )
        unshared_bill = max_(unit_bill - spm_unit.sum(bill_share), 0)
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

        def cap(charge, maximum):
            # When the rate matrix prices nothing (the care schedule is
            # unreported, the general survey and microdata case), the
            # reimbursement falls back to the charge.
            return where(maximum > 0, min_(maximum, charge), charge)

        out_of_home = spm_unit.sum(
            cap(private_charge, state_maximum) * (covered & ~in_home)
        )
        # One in-home provider serves the family (392 NAC 4-003(C)), so the
        # charges for all the children share one maximum.
        at_home = covered & in_home
        in_home_payment = cap(
            spm_unit.sum(private_charge * at_home),
            spm_unit.sum(state_maximum * at_home),
        )
        reimbursement = out_of_home + in_home_payment
        family_fee = spm_unit("ne_child_care_subsidy_family_fee", period)
        return max_(reimbursement - family_fee, 0)
