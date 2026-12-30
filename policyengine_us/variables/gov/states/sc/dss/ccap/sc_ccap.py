from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sc.dss.ccap._reported_person_input import (
    reported_person_input,
)


class sc_ccap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "South Carolina CCAP benefit amount"
    definition_period = MONTH
    defined_for = "sc_ccap_eligible"
    reference = (
        "https://www.scchildcare.org/media/ubhdm1at/1-13-2025_policy-manual.pdf#page=171",
        "https://www.scchildcare.org/media/cr5dc51w/submitted-version-of-the-ccdf-ffy-2025-2027-for-south-carolina-as-of-7-1-24pdf.pdf#page=17",
    )

    def formula(spm_unit, period, parameters):
        copay = spm_unit("sc_ccap_copay", period)
        person = spm_unit.members
        monthly_cap = person("sc_ccap_maximum_weekly_benefit", period) * (
            WEEKS_IN_YEAR / MONTHS_IN_YEAR
        )
        year = period.this_year
        reported = reported_person_input(person, "pre_subsidy_childcare_expenses", year)
        expenses = max_(person("pre_subsidy_childcare_expenses", year), 0)
        in_care = person("sc_ccap_in_care", period)
        payer = person("is_tax_unit_head_or_spouse", year) & ~in_care
        payer_bill = spm_unit.sum(where(payer & reported, expenses, 0))
        reported = reported & ~payer

        # A payer may have repeated the itemized bills or the family total.
        family_expenses = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        # Zeros for everyone in care leave the total unallocated. Beside a
        # blank or a positive bill, a zero still identifies free care.
        all_zero = (family_expenses > 0) & ~spm_unit.any(
            in_care & (~reported | (expenses > 0))
        )
        family_expenses = where(
            (family_expenses == 0) & ~spm_unit.any(reported),
            payer_bill / MONTHS_IN_YEAR,
            family_expenses,
        )
        reported = reported & ~(in_care & spm_unit.project(all_zero))
        child_expenses = where(reported, expenses / MONTHS_IN_YEAR, 0)
        covered_child_expenses = spm_unit.sum(min_(child_expenses, monthly_cap))

        # Allocate unitemized expenses among children in care with no bill
        # reported. The covered share excludes children with no authorization.
        unitemized = max_(family_expenses - spm_unit.sum(child_expenses), 0)
        covered = monthly_cap > 0
        share_of_bill = ~reported & (in_care | covered)
        # If a child is below the minimum hours, split the bill by weekly hours,
        # as long as they are known for everyone who shares it. Else split evenly.
        hours = person("sc_ccap_weekly_care_hours", period)
        below_minimum = ~person("sc_ccap_meets_minimum_care_hours", period)
        split_by_hours = spm_unit.any(share_of_bill & below_minimum) & ~spm_unit.any(
            share_of_bill & (hours <= 0)
        )
        weight = share_of_bill * where(spm_unit.project(split_by_hours), hours, 1)
        total_weight = spm_unit.sum(weight)
        covered_share = spm_unit.sum(weight * covered) / where(
            total_weight > 0, total_weight, 1
        )
        covered_unitemized = min_(
            unitemized * covered_share,
            spm_unit.sum(where(share_of_bill, monthly_cap, 0)),
        )
        return max_(covered_child_expenses + covered_unitemized - copay, 0)
