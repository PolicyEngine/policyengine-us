from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    group_member_indices,
)
from policyengine_us.variables.household.demographic.tax_unit.surviving_spouse_eligible import (
    shares_marital_unit_with_spouse,
)


class self_employed_health_insurance_employer_plan_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for a subsidized employer health plan (self-employed health insurance deduction)"
    documentation = (
        "The model identifies people whose employer-plan eligibility bars "
        "their Form 7206 line 1 deduction under 26 U.S.C. 162(l)(2)(B). For "
        "the head and spouse, the model counts has_esi, offered_esi, a "
        "supplied offered_aca_disqualifying_esi, or employer contributions of "
        "SOME or ALL as access through their own or their spouse's employer. "
        "The "
        "model bars both joint filers if either meets that test. For tax unit "
        "dependents, the model counts only their own employer contributions "
        "of SOME or ALL. It ignores their enrollment and offer flags because "
        "those inputs can describe a parent's plan. Treasury includes related "
        "individuals in employer offers under 26 CFR 1.36B-2(c)(3)(i)(A); "
        "Congress does not list a parent's employer for the dependent's "
        "deduction. The model misses a dependent's own subsidized employer "
        "enrollment or offer without contributions of SOME or ALL. Entering "
        "a parent's family-plan contribution on the dependent instead bars "
        "the dependent, because the model reads it as their own employer's "
        "contribution. A qualifying plan established by the person's own "
        "partnership, or S corporation in which they own more than 2%, does "
        "not trigger the statutory employer-plan bar (sections 162(l)(5) and "
        "1372(a) and Notice 2008-1 for S corporations; the Form 7206 "
        "instructions for partners). Enter that business's eligible premium "
        "payments or reimbursements in health_insurance_premiums, without "
        "recording those payments as employer contributions of SOME or ALL. "
        "Setting has_esi or offered_esi, or supplying "
        "offered_aca_disqualifying_esi, for that plan still bars a filer's "
        "deduction in the model, because the inputs cannot "
        "distinguish it from another employer's plan. Retain flags for "
        "subsidized coverage through an unrelated employer. Keep coverage "
        "flags accurate for ACA calculations; the current inputs cannot "
        "represent every own-business plan for both calculations. "
        "The model assumes a subsidy when a filer has ESI or an employer "
        "offer, and assumes that each joint filer can join the other's plan. "
        "A spouse on another return bars the deduction when the spouse has "
        "an employer plan with esi_family_coverage_offered set to true. "
        "Setting esi_family_coverage_eligible to false for the self-employed "
        "person or recording a decree of separation for either spouse "
        "prevents this bar. The inputs identify neither the employer "
        "maintaining a plan nor its subsidy. The model cannot distinguish "
        "an unsubsidized plan, a joint filer's plan the other filer cannot "
        "join, or a parent's plan for a nondependent filer, "
        "such as a 25-year-old. It counts an offer recorded in offered_esi "
        "whether or not the offer is affordable or provides minimum value, "
        "because section 162(l)(2)(B) turns on eligibility to participate. It "
        "reads offered_aca_disqualifying_esi only when that value is supplied: "
        "the calculated value depends on household income, which includes "
        "this deduction. No input records a QSEHRA; the model counts "
        "one only through the contribution category. Congress bars premiums "
        "month by month; the model applies annual eligibility to the whole "
        "year. The model cannot establish the taxpayer's access to a "
        "dependent's or under-27 "
        "child's employer plan. The model would create a cycle if it read "
        "filing status here, because that status depends on dependents' "
        "incomes and this deduction. Congress applies separate eligibility "
        "tests to medical and long-term care plans under section "
        "162(l)(2)(B)(i)-(ii). The model bars only line 1 premiums because no "
        "input records employer long-term care plan eligibility; eligible "
        "long-term care premiums still enter the deduction on line 2."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/162#l_2_B",
        "https://www.irs.gov/pub/irs-prior/f7206--2025.pdf#page=1",  # Line 1, first bullet
        # Plans established under a partnership or an S corporation
        "https://www.irs.gov/pub/irs-prior/i7206--2025.pdf#page=1",
        "https://www.irs.gov/pub/irs-prior/i7206--2025.pdf#page=2",  # Other coverage
        "https://www.irs.gov/pub/irs-prior/i1040gi--2022.pdf#page=88",  # Line 17, before Form 7206
        "https://www.ecfr.gov/current/title-26/section-1.36B-2#p-1.36B-2(c)(3)(i)(A)",
        # PDF pages 3-4: own-business plans and the other-coverage condition
        "https://www.irs.gov/pub/irs-drop/n-08-01.pdf#page=3",
    )

    def formula(person, period, parameters):
        contribution = person(
            "employer_contribution_to_health_insurance_premiums_category",
            period,
        )
        contribution_status = contribution.possible_values
        employer_pays = (contribution == contribution_status.SOME) | (
            contribution == contribution_status.ALL
        )
        filer = person("is_tax_unit_head_or_spouse", period)
        # Read filers' enrollment and offer flags as access through their own
        # or spouse's employer. A dependent's flags can describe a parent's
        # plan, so require their own employer's contribution instead.
        offered = person("offered_esi", period)
        # NOTE: The calculated offered_aca_disqualifying_esi reads aca_magi,
        # which includes this deduction, so only a supplied value is read.
        if has_input_for_period(
            person.simulation, "offered_aca_disqualifying_esi", period
        ):
            offered = offered | person("offered_aca_disqualifying_esi", period)
        own = employer_pays | (filer & (person("has_esi", period) | offered))
        # Either joint filer's eligibility bars both filers. A dependent's
        # employer contribution does not establish a parent's access.
        filer_own = own & filer
        # 26 U.S.C. 162(l)(2)(B) names the employer of the taxpayer's spouse
        # and doesn't ask for a joint return. A spouse on another return
        # counts if that spouse's own plan is open to family members.
        married = shares_marital_unit_with_spouse(person, period) & ~person(
            "is_separated_under_decree", period
        )
        family_plan = (
            filer_own & married & person("esi_family_coverage_offered", period)
        )
        own_row = np.arange(person.count)
        tax_units = person.tax_unit.reference_entity.members_entity_id
        spouse_plan = np.zeros(person.count, dtype=bool)
        for other in group_member_indices(person.marital_unit):
            spouse_plan |= (
                (other >= 0)
                & (other != own_row)
                & (tax_units[other] != tax_units)
                & family_plan[other]
            )
        # Set this entry to false for a spouse whom the plan doesn't cover.
        spouse_plan &= person("esi_family_coverage_eligible", period)
        return own | (
            filer & (person.tax_unit.any(filer_own) | (married & spouse_plan))
        )
