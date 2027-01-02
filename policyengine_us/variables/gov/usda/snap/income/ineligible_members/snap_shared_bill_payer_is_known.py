from policyengine_us.model_api import *


class snap_shared_bill_payer_is_known(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Payer of the SNAP household's shared bills is known"
    documentation = (
        "Whether the entries show who pays the bills that are entered for the "
        "whole SPM unit, such as a mortgage or child care. They do if "
        "share_of_spm_unit_bills_paid is entered, if Texas treats all bills as "
        "paid by the prorated members, or if everyone at home who doesn't count in "
        "full is a child who can't be the payer: under 18, without income or "
        "wages, not a parent and not the head or spouse of a tax unit. In that "
        "last case an adult who counts in full has to live there, and a member "
        "who counts in full or the whole unit has to have income."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(2)(iii)"
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        year = period.this_year
        entered = add(spm_unit, year, ["share_of_spm_unit_bills_paid"]) > 0
        prorated_pay_all = spm_unit("snap_prorated_members_pay_all_bills", period)
        counts_in_full = person("snap_income_counted_share", period) == 1
        has_income = person("snap_own_income_person", period) > 0
        adult = person("is_adult", year)
        p = parameters(period).gov.usda.snap.income.sources
        # The wages of a child in school aren't SNAP income, but can pay a bill.
        has_wages = add(person, period, p.earned) > 0
        can_pay = (
            has_income
            | has_wages
            | adult
            | person("is_parent", year)
            | person("is_tax_unit_head_or_spouse", year)
        )
        unit_aid = add(spm_unit, period, p.unearned_spm_unit) > 0
        resident = person("is_snap_institution_resident", period)
        only_full_count_members_pay = (
            ~spm_unit.any(~counts_in_full & ~resident & can_pay)
            & spm_unit.any(counts_in_full & adult)
            & (spm_unit.any(counts_in_full & has_income) | unit_aid)
        )
        return entered | prorated_pay_all | only_full_count_members_pay
