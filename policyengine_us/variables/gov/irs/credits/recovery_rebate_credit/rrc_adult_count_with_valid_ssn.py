from policyengine_us.model_api import *


class rrc_adult_count_with_valid_ssn(Variable):
    value_type = int
    entity = TaxUnit
    definition_period = YEAR
    label = "Eligible filers with qualifying SSNs for the Recovery Rebate Credit"
    reference = (
        # Subsections (d)(2) and (g)(1)(A)-(B).
        "https://uscode.house.gov/us/usc/t26/s6428/#g-1",
        # Subsections (d)(2) and (g)(1)-(2).
        "https://uscode.house.gov/us/usc/t26/s6428A/#g-1",
        # Subsections (c)(2) and (e)(2)(A)-(B).
        "https://uscode.house.gov/us/usc/t26/s6428B/#e-2",
    )

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # The 2020 rebates need an SSN as section 24(h)(7) defines it, valid for
        # work (IRC 6428(g)(3), 6428A(g)(4)). The 2021 rebate takes any SSN
        # (IRC 6428B(e)(2)(D)). No input says who has an SSN that is not valid
        # for work, so 2021 leaves those people out too.
        has_valid_ssn = person("has_ssn_valid_for_work", period)
        # An "eligible individual" excludes "any individual with respect to
        # whom a deduction under section 151 is allowable to another
        # taxpayer" (IRC 6428(d)(2), 6428A(d)(2)) or "who is a dependent of
        # another taxpayer" (IRC 6428B(c)(2)): a claimability test.
        claimable = person("claimable_as_dependent_on_another_return", period)
        eligible = has_valid_ssn & ~claimable
        count = tax_unit.sum(head_or_spouse & eligible)
        if period.start.year not in (2020, 2021):
            return count

        # Identify the two joint filers before testing either one's eligibility.
        joint = tax_unit("tax_unit_is_joint", period)
        identified = tax_unit.sum(head_or_spouse)
        candidate = (
            ~head_or_spouse
            & ~person("is_tax_unit_dependent", period)
            & person("is_related_to_head_or_spouse", period)
        )
        remaining = tax_unit.sum(candidate)
        answer = tax_unit("rrc_absent_joint_filer_eligible", period)
        # NO identifies the second filer as absent, so the relative is someone else.
        absent_ineligible = (identified == 1) & (answer == answer.possible_values.NO)
        complete = (identified + remaining == 2) & ~absent_ineligible
        additional = where(complete, tax_unit.sum(candidate & eligible), 0)
        missing = (identified == 1) & (remaining == 0)
        absent = missing & (answer == answer.possible_values.YES)
        return where(joint, min_(count + additional + absent, 2), count)
