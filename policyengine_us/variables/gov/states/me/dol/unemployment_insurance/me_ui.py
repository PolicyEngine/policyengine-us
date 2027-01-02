from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    can_claim_shared_children,
    filers,
    weeks_without_other_filer,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_benefits_already_paid import (
    benefits_left,
    possible_cut,
    runs_out_as_shown,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_dependent_allowance import (
    allowance_passes_to_spouse,
    child_allowance,
    claims_weeks,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_weekly_benefit_amount import (
    claim_rate,
)
from policyengine_us.variables.gov.states.me.dol.unemployment_insurance.me_ui_weekly_payable import (
    weekly_with_allowance,
)


class me_ui(Variable):
    documentation = """
    Annual Maine regular Unemployment Insurance benefit.

    The maximum benefit amount caps regular benefits only; dependents'
    benefits are paid on top for each week a regular benefit is paid.

    The head claims shared children first. The spouse claims them in paid
    weeks in which the head isn't paid.
    The second filer can claim shared children in those weeks only if
    the filers share a marital unit or at least one dependent's parent IDs
    leave open that the second filer is a parent. Unmarried filers should
    enter separate marital units and both parent IDs for each child.
    The model works those weeks out from
    both filers' unemployment_insurance_benefit_year_start_day. If either is
    blank, it takes both claims to start together. Nothing passes to the spouse
    in these cases:
    - The filing day of either claim keeps the result of January 1
      (me_ui_weekly_benefit_amount), and the inputs don't show that a claim from
      last year runs out of money this year. If they show it and the allowance
      passes, a child who the parent ids show to be somebody else's counts for
      neither of them. The same goes if the allowance could pass but has to wait,
      because nothing shows what the other claim from last year was paid (the last
      point in this list).
    - The claim is under the terms before October 18, 2021
      (me_ui_dependent_allowance).
    - Nothing shows what a claim from last year was paid before January 1, its
      last payment can fall in this year, and the allowance is under twice the
      amount by which that payment can be cut. The model pays a full last week,
      so the allowance could take the couple further from the law. To settle it,
      enter what the claim was paid (me_ui_benefits_already_paid).

    Later benefit years. "[A]n individual may not receive benefits in a
    benefit year unless, subsequent to the beginning of the next preceding
    benefit year during which that individual received benefits, that
    individual performed services and earned remuneration for such services in
    an amount equal to or greater than 8 times that individual's weekly
    benefit amount in employment by an employer in the benefit year being
    established" (26 M.R.S. § 1192-A(2)(F)). Enter that history in
    unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The
    defaults describe a first claim. A claimant marked as paid whose pay is
    left at zero gets no benefits. A claimant who falls short gets no benefits
    either, though failing this test does not change
    me_ui_weekly_benefit_amount: as the model reads § 1043(5) and (24), the
    test is not part of what sets up a benefit year.
    - Which earlier year: the last one that paid benefits under Maine's law, a
      combined-wage claim that Maine paid included (20 C.F.R. § 616.8(a)). If
      the most recent year paid nothing but an older one did, look past it:
      mark unemployment_insurance_received_in_prior_benefit_year true and
      count pay from the start of the year that paid. That is how the model
      reads "the next preceding benefit year during which that individual
      received benefits"; we found no source that confirms it. The state's
      2010 and 2015 guides count from "the beginning of the first benefit
      year", which fits a claimant with only one earlier year; for one with
      more, the model follows the statute. One partial payment is enough. So
      is a year that paid only work-sharing benefits, as the model reads
      § 1043(4), which defines benefits as money payable under the chapter. A
      year that paid nothing, or in which the claimant served only the unpaid
      waiting week, does not trigger the test. A claim withdrawn before it
      paid anything counts as never filed (§ 1194(13)). Not settled: a year
      under another state's law, though § 1043(4) points to leaving it out,
      and a year whose benefits were later repaid.
    - Weekly benefit amount: the new claim's, which the model computes. The
      last words of the rule say which amount to use, not when the work must
      be done. In 1971 the rule read "8 times his weekly benefit amount in the
      benefit year being established" (P.L. 1971, c. 538, § 24), and a 1985
      act put "in employment by an employer" in the middle of that phrase
      (P.L. 1985, c. 348, § 5). The amount leaves out the dependents'
      allowance, which § 1191(6) pays "in addition". If the state later
      corrects the wages behind it, enter the corrected base-period wages; the
      law does not say which figure to use, so that is the model's choice.
      Maine does not use unemployment_insurance_prior_weekly_benefit_amount.
    - Pay to count: gross pay for covered work done since that year began,
      which means "employment" (§ 1043(11)) by an "employer" (§ 1043(9)). The
      rule says "earned", so include pay that is not yet paid. Include
      part-time pay earned while drawing benefits. Include tips, commissions
      and bonuses for that work: the rule does not define remuneration, but
      § 1043(19) names them in defining wages. That year normally began on the
      Sunday of the week its claim was filed (Rules 12-172, ch. 3, § 1(G), and
      both guides). For a claim filed by mail, it can be the Sunday of the
      week before the week of the postmark, if the claimant last worked in
      that earlier week (§ 1(G)(3) of the same rule). Governments and
      nonprofits that reimburse the fund instead of paying contributions are
      employers too (§§ 1043(9) and 1221(10)). The state's 2010 guide asks for
      an employer "that pays unemployment taxes"; the model follows the
      statute.
    - Pay to leave out: pay for work done before that year began;
      self-employment income, unless § 1043(11)(E) treats the work as
      employment; and pay for other work that § 1043(11) keeps out of
      employment, such as railroad work, State National Guard service, and
      work done in another state that its law covers (on a combined-wage claim
      that Maine pays, this is not settled; see below). The Law Court did not
      count general assistance that a city tied to library work (427 A.2d 961,
      1981). The city set the aid first and worked out the hours from it, the
      aid would have continued if the claimant became disabled, and the work
      could not displace city employees, so the claimant had earned continued
      eligibility for aid and not pay.
    - Payments that § 1043(19)(B) and (D) leave out of wages: the rule says
      "remuneration", not "wages", so whether those lists apply to this test
      is not settled. Leaving the payments out is the model's choice. They
      are: under an employer's plan, medical or hospital expenses for sickness
      or accident disability, death benefits, and workers' compensation for
      sickness or accident disability, other than the payments that paragraph
      F names (see the next point); payments for sickness or accident
      disability, or for related medical or hospital expenses, made more than
      six calendar months after the last month worked for that employer; the
      employee's share of federal payroll tax that an employer pays, without
      deducting it, for work in the employer's private home or farm work;
      payments, other than vacation or sick pay, made after the month the
      claimant turns 62 for a period without work, when no later work is
      expected in return; a nominal fee or stipend to a volunteer whose
      service § 1043(11)(F)(35) keeps out of employment; and payments that are
      not wages under 26 U.S.C. § 3306(b)(5) and (r). Section 1043(19)(E)
      counts some payments anyway, such as those subject to the federal
      unemployment tax.
    - Not settled: severance, vacation, sick and holiday pay, pay in lieu of
      notice, and back pay for time not worked. Section 1043(19) names
      "severance or terminal pay" as wages, but this rule asks for pay for
      services performed. Final wages for work already done since that year
      began do count. Also not settled: the workers' compensation and
      occupational disease payments that paragraph F itself treats as "wages
      for insured work" (39-A M.R.S. §§ 608 and 609, and §§ 54, 55, 188 and
      189 of former Title 39), because this rule asks for pay for services;
      another state's covered work, where the claim is a combined-wage claim
      that Maine pays; and pay in the base period of an unpaid year in between
      that was set up on an alternate base period (§ 1043(3-A)). The model
      counts whatever is entered.
    - Federal civilian and military work: § 1043(11)(F) keeps it out of
      employment, except work for federal instrumentalities that Congress lets
      states tax. Count that work when it is otherwise covered. A claim based
      on federal service assigned to Maine is paid on the terms that would
      apply if Maine's law had covered that service (5 U.S.C. §§ 8502(b) and
      8521(b)). The model reads that to count assigned service here; we found
      no Maine source that says so. For qualifying military service
      (§ 8521(a)(1)), enter the pay and allowances in the federal schedule
      that § 8521(a)(2) describes, not actual pay or basic pay alone.
      Use the pay grade at the latest discharge or release, and the schedule
      that applied when the first claim for the new benefit year was filed.
    - Work after the new claim is filed: the rule sets no end date and bars
      only receiving benefits, so the model's choice is to count later work.
      Section 1194(2) has the state apply paragraph F to the first claim of a
      benefit year, which can be read as a one-time test. In the 1981 case
      above the court weighed work done after the claim, but nobody argued
      timing, and we found no source on what the state does. If later work is
      what meets the test, count in weeks_unemployed only the weeks from then
      on, the unpaid waiting week included: a week is a waiting week only if
      the claimant was otherwise eligible for benefits for it
      (§ 1192-A(2)(E)(3)). Whether the earlier weeks become payable is not
      settled; leaving them out is the model's choice.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      add to the total any pay earned after the entry was made, and do not
      mark the claim's own benefit year as an earlier one. Enter its start
      day as a negative number. The model then keeps last year's
      me_ui_high_quarter_wages, me_ui_second_high_quarter_wages and
      me_ui_base_period_wages, if the new year has no entry for them. Without
      that day they grow with incomes, as for a new claim. Also enter the new year's own
      weeks_unemployed, which otherwise keeps the last number entered, and
      me_ui_gross_weekly_earnings, which grows with incomes when carried over,
      so enter it even if it has not changed. The result still will not match a
      continuing claim: in each calendar year the model charges a new waiting
      week. Without a start day it also applies the new year's base-period
      minimums and maximum weekly benefit amount.
    - The maximum benefit amount is for the whole benefit year (§ 1191(4)). A
      claim with a negative start day gets what its payments before January 1
      leave of it. Enter their regular part in
      me_ui_benefits_already_paid_reported, or last year's inputs for the same
      claim, with its start day (me_ui_benefits_already_paid). If neither shows
      the payments, the model gives a new maximum benefit, whatever the claim
      has already used.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - For a different claim, enter that claim's own history: if the claim you
      described before this one paid benefits, that claim's benefit year is
      now the earlier one. Enter every history input again, with false or zero
      for one that does not apply: each keeps the last value entered. Set the
      history inputs to false and zero only if no earlier year paid benefits
      under Maine's law.

    Enter unemployment_insurance_benefit_year_start_day for the later
    benefit year, counting back from January 1 for a continuing claim.
    The maximum weekly benefit amount and the requalification test use that
    date. The children's allowance uses it for the weeks in which only one
    filer is paid and for the terms in 2021 (see me_ui_dependent_allowance).
    Zero or a blank keeps January 1. For a continuing claim, me_ui_paid_weeks
    deducts the modeled waiting week even if it was served last year. Enter
    eleven weeks in weeks_unemployed for ten paid weeks remaining. This does
    not require serving another waiting week. Enter zero if exhausted.
    A claim whose filing day keeps the result of January 1 is paid at January 1's
    maximum. The other filer's claim is paid at the maximum of its own day. A
    continuing partial claim that is paid at January 1's maximum keeps a January 1
    refusal if opening it at that maximum would more than double the regular
    weekly benefit due after the earnings deduction.

    Claims filed June 1 to December 31. The law fixes the base-period wage
    minimums and the maximum weekly benefit amount when a claim is filed, and
    new amounts start each June 1 (§§ 1191(2) and 1192-A(2)(F)). The model
    tests wages against the minimums of the possible filing days for the
    entered start day. If the answers differ, January 1's answer stands.
    A blank, zero or future start past year-end uses January 1's minimums
    and maximum. Such a claim filed on or after June 1
    therefore uses the previous June's amounts. In 2026 it uses $7,193.04,
    $2,397.68 and $623, where a claim filed from June 1, 2026 has $7,494.72,
    $2,498.24 and $649. With a start day from June 1, 2026 it gets the $649.
    For requalification, a March 2026 start entered in 2027 still requires
    at most 8 x $623 = $4,984. A June 1, 2026 start entered in 2026 can
    require 8 x $649 = $5,192. The benefit year begins on the Sunday of the
    week of filing, or of the week before for some mailed claims (see "Pay to
    count" above). A claim for partial unemployment on an employer's form can
    be filed within 4 weeks from the week it covers (§ 2(D) of the same rule).
    So a claim with a start on a Sunday from May 3 to May 31, 2026 can have
    been filed before June 1 or from then on. The inputs don't show which, and
    where it matters the claim keeps the January 1 result. So do the claims
    with weekly earnings described above.

    Not modeled: the alternate base period (§ 1043(3-A)), which the model doesn't
    try by itself, though entering the wages of its quarters gives the result
    (me_ui_base_period_wages); extended base periods; nonmonetary eligibility
    and disqualifications; seasonal-employer limits; denials of benefits based
    on school wages between terms; offsets; prorating for days available; the
    dependents' allowance for incapacitated adult children; a dependent who
    is not the claimant's natural-born, adopted or stepchild, unless the parent
    ids show it (me_ui_dependent_allowance); which parent filed first when both
    parents claim; Extended Benefits,
    training extensions, and work sharing.

    Microsimulation limitation: the quarterly/base-period wage, weekly
    earnings and claim-history inputs default to zero or false and are not
    imputed, so this program is inert in dataset runs unless users supply
    them.
    """

    value_type = float
    entity = Person
    label = "Maine Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "me_ui_monetarily_eligible"
    reference = (
        "https://www.legislature.maine.gov/statutes/26/title26sec1191.html",
        "https://www.legislature.maine.gov/statutes/26/title26sec1192-A.html",
        "https://www.maine.gov/sos/sites/maine.gov.sos/files/inline-files/172c008-2024-045%20%28AMD%29.doc",
        # The test for a later benefit year
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1192-A.pdf#page=3",
        # Benefits and benefit year; employer; employment; wages; insured worker
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=2",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=4",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=6",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=15",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1043.pdf#page=18",
        "https://www.mainelegislature.org/legis/statutes/26/title26sec1194.pdf#page=1",
        "https://www.mainelegislature.org/legis/statutes/26/title26sec1194.pdf#page=5",
        "https://www.mainelegislature.org/legis/Statutes/26/title26sec1221.pdf#page=13",
        "https://www.mainelegislature.org/legis/Statutes/39-A/title39-Asec608.pdf",
        "https://www.mainelegislature.org/legis/Statutes/39-A/title39-Asec609.pdf",
        "https://lldc.mainelegislature.org/Open/Laws/1971/1971_PL_c538.pdf#page=12",
        "https://lldc.mainelegislature.org/Open/Laws/1985/1985_PL_c348.pdf#page=9",
        # Rules 12-172, chapter 3
        "https://www.law.cornell.edu/regulations/maine/department-12/division-172",
        # 427 A.2d 961 (Me. 1981)
        "https://static.case.law/a2d/427/cases/0961-01.json",
        # The state's 2010 and 2015 guides
        "https://lldc.mainelegislature.org/Open/Rpts/hd7096_u6w52_2010.pdf#page=12",
        "https://lldc.mainelegislature.org/Open/Rpts/kf3615_z99m264_2015.pdf#page=10",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.me.dol.unemployment_insurance
        payable = person("me_ui_weekly_payable", period)
        regular = person("me_ui_weekly_regular_payable", period)
        # § 1191(4): the maximum is for the whole benefit year, so what the claim was
        # paid before this year comes off it.
        left = benefits_left(person, period)
        paid_weeks = person("me_ui_paid_weeks", period)
        spouse = person("is_tax_unit_spouse", period)
        filer = filers(person, period)
        _, keeps_january = claim_rate(person, period, parameters)
        shows_an_end = person.tax_unit.any(filer & runs_out_as_shown(person, period))
        later_weeks = where(
            spouse
            & allowance_passes_to_spouse(person, period, parameters)
            & (~keeps_january | shows_an_end),
            weeks_without_other_filer(person, period, paid_weeks, p.waiting_weeks),
            0,
        )
        # Round the spouse's reduced benefit together with the allowance.
        allowance = child_allowance(person, period, parameters, january_count=False)
        own_payable = weekly_with_allowance(person, period, p.partial, allowance)
        # January's result counts every dependent. If the allowance passes from the head
        # to the spouse all the same, somebody else's child counts for neither of them.
        head = person("is_tax_unit_head", period)
        passes_on = (
            keeps_january
            & person.tax_unit.any(later_weeks > 0)
            & person.tax_unit.any(head & claims_weeks(person, period, parameters))
        )
        payable = where(passes_on, min_(payable, own_payable), payable)
        dependents_paid = payable - regular
        later_allowance = max_(own_payable - payable, 0) * later_weeks
        # Nothing shows whether these cuts fall in this year. If the allowance is at
        # least twice their sum, the couple isn't further from the law with it than
        # without it, whether the claim runs out this year or not. It can be if the
        # money ran out before January 1 and weeks are still entered. Only the amount
        # paid shows that.
        cuts = where(filer, possible_cut(person, period, parameters), 0)
        # Keep the January child exclusion above even when the second filer
        # cannot claim the shared children.
        passes = can_claim_shared_children(person, period) & (
            later_allowance >= 2 * person.tax_unit.sum(cuts)
        )
        return (
            min_(regular * paid_weeks, left)
            + dependents_paid * paid_weeks
            + where(passes, later_allowance, 0)
        )
