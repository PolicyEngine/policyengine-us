from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)
from policyengine_us.variables.household.expense.childcare._family_care_bill import (
    family_charges,
)
from policyengine_us.variables.household.expense.childcare.shares_childcare_bill import (
    default_childcare_bill_shares,
    older_child_shares_bill,
)


class ky_ccap_daily_benefit(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Kentucky CCAP daily benefit per child"
    definition_period = MONTH
    defined_for = "ky_ccap_eligible_child"
    documentation = (
        "Kentucky pays each covered child's daily rate, up to what the "
        "provider charges for that child. If a family enters one bill for all "
        "care, each person's shares_childcare_bill entry takes priority. "
        "Otherwise children with care days share it equally. Blank care days "
        "mean no care, so the other children in care carry the whole bill. "
        "Enter a charge of $0 for free care. If prices differ, enter each "
        "child's own charge (pre_subsidy_childcare_expenses). An 18-year-old "
        "must also meet the shared bill's caretaker rules, and then shares it "
        "even if a younger child lives there. If a child in care is "
        "outside the program, for example too old, each child of the family "
        "keeps an equal share instead, because the entries don't say how much "
        "of the bill is for the covered child."
    )
    reference = (
        # PDF pages 10-11.
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/10239/document.engrossed.pdf#page=10",
        "https://apps.legislature.ky.gov/law/kar/registers/49Ky_R_2022-23/02_Aug.pdf#page=70",
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/15544/document.engrossed.pdf#page=11",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/dcc300kymaxpaymentchart.pdf#page=1",
    )

    def formula(person, period, parameters):
        # 922 KAR 2:160 Section 10(1)-(4): the per-child daily maximum is the
        # DCC-300 rate plus any rate supplements, capped at the provider's charge
        # to the general public (Section 10(4)).
        p = parameters(period).gov.states.ky.dcbs.ccap
        daily_rate = person("ky_ccap_daily_rate", period)
        # Section 10(3) special-care rate: a daily supplement for a child with
        # a special need. We approximate special-need status with is_disabled
        # and has_developmental_delay.
        has_special_need = person("is_disabled", period.this_year) | person(
            "has_developmental_delay", period.this_year
        )
        under_court_supervision = person("is_under_court_supervision", period.this_year)
        age = person("age", period.this_year)
        # Section 10(3)(b) uses the same age band as Section 3(1)(b).
        incapable = person("is_incapable_of_self_care", period.this_year)
        teen_special_care = (
            (incapable | under_court_supervision)
            & (age >= p.eligibility.child_age_limit)
            & (age < p.eligibility.special_needs_child_age_limit)
        )
        special_care_supplement = where(
            has_special_need | teen_special_care, p.supplements.special_care, 0
        )
        # We don't track provider accreditation (Section 10(2)(a)) or
        # nontraditional-hours care (Section 10(2)(b)) at the moment, so those
        # rate supplements are not applied.
        total_rate = daily_rate + special_care_supplement
        # Section 10(4): reimbursement is capped at the amount the provider
        # charges the general public.
        monthly_care_days = person(
            "childcare_attending_days_per_month", period.this_year
        )
        has_care_days = monthly_care_days > 0
        year = period.this_year
        spm_unit = person.spm_unit
        charge = "pre_subsidy_childcare_expenses"
        charges = person(charge, year)
        # Computed shares are not itemized charges. When a person input
        # exists, Core marks omitted amounts as -0.0 and free care as +0.0.
        supplied = has_input_for_period(person.simulation, charge, year)
        itemized = supplied & spm_unit.any(charges != 0)
        free_care = supplied & (charges == 0) & ~np.signbit(charges)
        # A sharing entry applies only to the person who supplied it.
        # Core fills every other person's flag with False.
        sharing = "shares_childcare_bill"
        shares = person(sharing, year)
        has_entries = has_input_for_period(person.simulation, sharing, year)
        if has_entries:
            entered = reported(person, sharing, year)
            if not entered.any():
                # A direct array supplies every person's answer.
                entered = person.filled_array(True)
            inferred = default_childcare_bill_shares(person, year, parameters)
        else:
            entered = False
            inferred = shares

        # At 18, use the shared bill's caretaker and spouse checks. The usual
        # split leaves out an 18-year-old who lives with a younger child, so
        # run the checks for them here.
        covered_child = person("ky_ccap_eligible_child", period)
        older_child = has_care_days & covered_child & (age >= 18)
        if older_child.any():
            older_child = older_child & older_child_shares_bill(
                person, year, parameters
            )
        attending_child = (
            has_care_days
            & (person("is_child", year) | covered_child)
            & ((age < 18) | inferred | older_child)
        )
        sharers = where(entered, shares, attending_child) & ~free_care
        uncovered_child_in_care = spm_unit.any(sharers & has_care_days & ~covered_child)
        # Keep the usual split for care outside the program. When someone
        # enters a flag, Core skips that split even for other families.
        keep_charges = uncovered_child_in_care
        if has_entries:
            usual = where(entered, shares, inferred) & ~free_care
            sharers = where(uncovered_child_in_care, usual, sharers)
            # Leave other families' entered charges alone.
            keep_charges = uncovered_child_in_care & supplied & ~spm_unit.any(entered)
        splits_bill = ~itemized & ~keep_charges
        bill = spm_unit("spm_unit_pre_subsidy_childcare_expenses", year)
        share = bill / max_(spm_unit.sum(sharers), 1)
        # Beside a family that lists charges, Core drops the usual split too.
        kept = family_charges(person, year)
        pre_subsidy = (
            where((bill > 0) & splits_bill, share * sharers, kept) / MONTHS_IN_YEAR
        )

        daily_charge = np.divide(
            pre_subsidy,
            monthly_care_days,
            out=np.zeros_like(pre_subsidy, dtype=float),
            where=has_care_days,
        )
        return max_(min_(total_rate, daily_charge), 0)
