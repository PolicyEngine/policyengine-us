from policyengine_us.model_api import *
from policyengine_us.variables.gov.states._ui_dependent_allowance import (
    can_claim_shared_children,
    filers,
    weeks_without_other_filer,
)
from policyengine_us.variables.gov.states.unemployment_insurance_benefit_year_start_day import (
    benefit_year_start_dates,
)
from policyengine_us.variables.gov.states.ct.dol.unemployment_insurance.ct_ui_dependent_allowance import (
    capped_allowance,
    spouse_index,
)


class ct_ui(Variable):
    documentation = """
    Annual Connecticut Unemployment Insurance benefit. Implements monetary
    eligibility (Conn. Gen. Stat. § 31-235(a)(3)), the wage test for a later
    benefit year (§ 31-236(a)(8)), the total unemployment benefit rate with its
    minimum and maximum (§ 31-231a), the dependency allowance (§ 31-234), total
    and partial weekly benefits (§§ 31-228, 31-229), the benefit year
    (§ 31-230(a)) and the maximum benefit amount (§ 31-231b).

    The head claims shared children first, and the spouse claims them in paid
    weeks in which the head isn't paid.
    The second filer can claim shared children in those weeks only if
    the filers share a marital unit or at least one dependent's parent IDs
    leave open that the second filer is a parent. Unmarried filers should
    enter separate marital units and both parent IDs for each child.
    A child named to one filer never passes
    to the other. Children stay on their own return. The two co-resident
    filers in a marital unit can file separately. With more filers, only
    a joint pair counts. A disabled or pregnant spouse who also collects counts as a
    nonworking spouse in the weeks in which only the other spouse is paid. The
    model works those weeks out from both filers'
    unemployment_insurance_benefit_year_start_day. If either is blank, it takes
    both claims to start together, which gives the fewest such weeks.

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers, with constant weekly earnings, starting from the
    full maximum benefit amount. weeks_unemployed counts only weeks of
    unemployment as chapter 567 defines them. In a week of total
    unemployment the claimant performs no services for which remuneration is
    payable, except service for a town, city or other political subdivision
    in lieu of a delinquent tax "and for which no other remuneration is
    payable", and engages in no self-employment (§ 31-228). A week of partial
    unemployment is "any week of less than full-time work" in which
    remuneration is less than one and one-half times the rate "rounded to the
    next highest dollar" (§ 31-229). A week of full-time work is not a week
    of unemployment whatever it pays, so it does not belong in
    weeks_unemployed, and ct_ui_gross_weekly_earnings describes a
    representative week of less than full-time work. Counted weeks remain
    subject to the partial-benefit reduction and to the maximum benefit
    amount, so a counted partial week can pay $0 and no benefit is paid once
    the maximum is used up.

    The model counts up to 52 weeks in a standard benefit year. Chapter 567
    contains no waiting-period provision, and U.S. DOL's Comparison of State
    UI Laws (Table 3-7) lists no waiting period for Connecticut, so no week
    is deducted. § 31-231b separately limits the dollar total of benefits,
    not the number of weeks paid, so a partial claimant keeps drawing reduced
    benefits beyond 26 weeks until twenty-six times the rate is used up or
    the benefit year ends; CT DOL's benefits
    guide says a partial claimant "may receive benefits for more than 26 weeks
    but is still limited to the same maximum benefits". The dependency
    allowance is paid "in addition to the unemployment benefits otherwise
    payable" and is not part of the rate (§ 31-234), so it is added on top of
    the capped benefits for each week in which a benefit is payable, including
    the final week that exhausts the maximum benefit amount. This follows U.S.
    DOL's Table 3-11, which gives Connecticut's 2023 maximum benefit as
    $18,278 to $20,228, twenty-six times the maximum rate without and with
    the $75 allowance.

    The minimum and maximum rates are those in force when the benefit year
    began, if unemployment_insurance_benefit_year_start_day is entered, and
    otherwise those of January 1 of the period.
    Under § 31-231a(b)(4)(A), any increase in the maximum rate takes effect
    on the first Sunday in October, and the maximum does not increase for
    benefit years beginning from the first Sunday in October 2024 until the
    first Sunday in October 2028. wba/max_amount.yaml keeps the true October
    dates. For example, CT DOL gives a claimant whose uncapped rate is $730 and
    whose claim is effective on October 1, 2023 a $721 rate ("new claims
    effective on or after October 1, 2023"). Without the start day the model's
    maximum is $703 in a 2023 run and $721 in a separate 2024 run.

    Later benefit years. A claimant is ineligible if, "having received benefits
    in a prior benefit year, the individual has not again become employed and
    been paid wages since the commencement of said prior benefit year in an
    amount equal to the greater of three hundred dollars or five times the
    individual's weekly benefit rate by an employer subject to the provisions
    of this chapter or by an employer subject to the provisions of any other
    state or federal unemployment compensation law" (§ 31-236(a)(8)). Enter
    that history in unemployment_insurance_received_in_prior_benefit_year and
    unemployment_insurance_insured_wages_since_prior_benefit_year. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Connecticut. A claimant marked as paid whose wages are
    left at zero gets no benefits and no dependency allowance.
    - Which earlier year: the last one in which Connecticut paid benefits,
      however long ago and even if only one partial payment. That includes a
      combined-wage claim that Connecticut paid (20 C.F.R. § 616.8(a)) and, as
      the model reads 5 U.S.C. §§ 8502(b) and 8521(b), benefits based on
      federal civilian or military service. If the most recent year paid
      nothing but an older one did, look past it: mark
      unemployment_insurance_received_in_prior_benefit_year true and count
      wages from the start of the year that paid. The statute says only "a
      prior benefit year"; abstracts of Board of Review decisions use the last
      year that paid.
    - Not settled about that year: whether a year counts if another state paid
      the benefits, or if they were later repaid. Leaving out another state's
      year is the model's choice. For a repaid year, the model follows what is
      marked.
    - Amount: the larger of $300 and five times the new benefit year's rate
      at the start of that year. The $300 is larger when the rate is below
      $60. Neither the statute nor the regulation (Regs., Conn. State Agencies
      § 31-236-55) says which year's rate to use. CT DOL's benefits guide uses
      "the weekly benefit rate calculated for your second benefit year", and
      abstracts of Board of Review decisions agree. The dependency allowance is
      not part of the rate (§ 31-234).
      unemployment_insurance_prior_weekly_benefit_amount is not used. If the
      state corrects the wages behind the new rate, enter the corrected ones.
      The law does not say which rate then applies, so that is the model's
      choice.
    - First day: that year normally began on the Sunday of the week its claim
      was filed (§ 31-230(a)). The regulations set another date for some
      claims, such as one backdated for good cause (Regs., Conn. State Agencies
      § 31-222-13(c)). If the state set another date, use that one.
    - Wages to count: pay for work done since that year began that was also
      paid since then, in a job covered by the unemployment insurance law of
      Connecticut, any other state or the federal government. CT DOL's guide
      names only "federal or Connecticut" law, but the statute includes other
      states'. Include wages that are also part of the new base period, tips
      reported to the employer (§ 31-222(b)(2)(E)) and, except for farm or
      domestic work, the cash value of noncash pay (§ 31-222(b)(1)). Wages are
      "all remuneration for employment" (§ 31-232b(b)), which the model reads
      to include a bonus for that work.
    - A job that never stopped: the statute asks that the claimant "again
      become employed", and no decision was found on a job held without a break
      since before that year began. Leaving out its pay is the model's choice.
      Do count a job that started after that year began, part-time work while
      drawing benefits included. The statute does not ask for a different
      employer, so also count a return to a former one after the job had ended.
      This rule replaces the wages input's own instruction to include part-time
      wages earned while drawing benefits.
    - Wages to leave out: pay for work done before that year began, even if it
      was paid later; self-employment income; and work that no state or federal
      unemployment insurance law covers, because wages here are pay for
      "employment". Connecticut's law does not cover, for example, work for
      one's own child or spouse (§ 31-222(a)(5)) or, as abstracts of Board of
      Review decisions say, National Guard duty. Workers' compensation is not
      wages (239 Conn. 233, as the statute's annotations summarize it). Nor is
      a payment without a real hiring: in 1958 a court refused to count $150
      that a claimant's spouse had paid for covering the spouse's practice
      (21 Conn. Supp. 144).
    - Severance, and vacation pay paid out when a job ends: leave them out.
      Section 31-222(b)(1) counts "dismissal payments" in "total wages", but
      § 31-232b(b), which defines wages for this test, does not name them. In
      1966 the state supreme court refused both kinds of pay to a claimant who
      was laid off just before the earlier year began and had not worked since
      (153 Conn. 691, on an earlier text of this test). Severance failed
      because wages end when employment does, and vacation pay because it makes
      up for lost wages. "Dismissal payments" joined "total wages" later, in
      1993, but abstracts of Board of Review decisions from 1998 and 2007, both
      affirmed on appeal, still refuse severance. Applying all this to a job
      that began after the earlier year did is the model's choice.
    - Back pay for time not worked: not settled by the statute. Abstracts of
      Board of Review decisions differ; the later ones do not count it for a
      claimant who never went back to work. Leaving it out for that claimant is
      the model's choice. For one who did go back, the model counts whatever is
      entered.
    - Not settled: vacation, holiday or sick pay during a new job; railroad
      pay, which § 31-222(a)(5)(C) disregards "in computing benefits"; and
      payments that § 31-222(b)(2) leaves out of the wages that employers pay
      contributions on, such as employer-plan payments for sickness, medical
      costs, retirement or death. That list is not written for this test. The
      model counts whatever is entered. Do not stop counting at the taxable
      wage base.
    - Federal civilian and military work: the model reads "federal unemployment
      compensation law" to include it, whatever the new claim is based on. No
      decision was found on full-time military service. For qualifying military
      service, enter the pay and allowances in the federal schedule that
      5 U.S.C. § 8521(a)(2) describes, not actual pay or basic pay alone. Use
      the pay grade at the latest discharge or release, and the schedule that
      applied when the first claim for the new benefit year was filed.
    - Work after the new claim is filed: count it. The statute gives a start
      and no end, so that is the model's choice. In 1959 a court upheld
      benefits for a claimant who did the work after filing, though no one
      argued that it came too late (21 Conn. Supp. 203). Abstracts of several
      Board of Review decisions ask about wages paid before filing, but we
      found none that decides whether later pay is too late. If later work is
      what meets the test, count in weeks_unemployed only the weeks after that.
      Whether earlier weeks become payable is not settled; leaving them out is
      the model's choice.
    - An otherwise valid claim that fails this test still starts a benefit
      year by the terms of § 31-230(a), which does not list this test. Whether
      the state treats it that way is not settled. Failing this test does not
      change ct_ui_weekly_benefit_amount.
    - The claim-history inputs carry over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a claim that
      continues past January 1, keep describing the same earlier benefit year,
      and do not mark the claim's own benefit year as an earlier one. If more
      wages have been paid, enter one new total: all the wages to count since
      the earlier year began. Enter the claim's
      start day as a negative number. The model then keeps last year's
      ct_ui_high_quarter_wages, ct_ui_second_high_quarter_wages and
      ct_ui_base_period_wages, if the new year has no entry for them. Without
      that day they grow with incomes, as for a new claim. Also enter the new year's own weeks_unemployed,
      which otherwise keeps the last number entered, and
      ct_ui_gross_weekly_earnings, which grows with incomes when carried over,
      so enter it even if it has not changed.
    - For a different claim, enter that claim's own history. If the claim you
      described before it paid benefits, that claim's benefit year is now the
      earlier one. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if Connecticut paid no benefits in any
      earlier year.

    Enter unemployment_insurance_benefit_year_start_day for the later
    benefit year, counting back from January 1 for a continuing claim.
    The rate, the wage tests, the maximum benefit amount and the weeks in
    which only one spouse is paid use that date. Zero or a blank keeps
    January 1. Enter only the remaining weeks in weeks_unemployed. Enter
    zero if the claim is exhausted.

    Claims that run past January 1. The model works out each calendar year on
    its own. It gives a new maximum benefit amount, whatever the claim has
    already used. A claim keeps the rate of its own benefit year (§ 31-228).
    Without a start day the model applies the minimum and maximum rates of the
    new January 1, so it gets some claims wrong.
    - Minimum: take claims that meet every other rule. One that began in 2026
      with base-period wages of $1,760.00 to $1,799.99 is wrongly refused in
      2027, and one at the $44 rate that still qualifies is paid at $45. The
      model also wrongly refuses a 2025 claim with $1,680.00 to $1,759.99 in
      2026, a 2024 claim with $1,600.00 to $1,679.99 in 2025, and a 2023
      claim with $600.00 to $1,599.99 in 2024. This cannot change the test for
      a later benefit year, because five times any of these minimums is below
      $300.
    - Maximum: a claim that began in September 2023 with wages for the maximum
      is paid $721 a week in 2024 instead of $703, and needs $3,605 instead of
      $3,515 for a later benefit year. With the start day entered the model
      uses $703 and $3,515. A December 2023 start uses $721 even in a 2023 run.

    Not modeled: a claim whose benefit year spans two calendar years (no
    balance or prior payments carry across January 1); the 53rd week that § 31-230(a) adds when
    a benefit year would otherwise end before the end of the third complete
    calendar quarter after the one it began in; the alternative base period
    (§ 31-230(b)) and the base period for claimants receiving workers'
    compensation or on sick or disability leave (§ 31-230(a)); interstate
    claims: the model treats a Connecticut resident as a Connecticut claimant
    and gives no Connecticut benefit to a nonresident whose service was
    localized in Connecticut (§ 31-222(a)(2)), and combined wage claims
    (§ 31-255) are not modeled; the $15 minimum rate that applies while the
    federal government pays a fully federally funded supplement
    (§ 31-231a(a)(2)-(3), (b)(2)-(3)) and other emergency (COVID-era) waivers;
    the regulation's NCCI codes that identify construction workers
    (§ 31-231a(c); ct_ui_construction_worker is an input); non-monetary
    eligibility (able, available and work search, registration, reemployment
    services, § 31-235(a)(1), (2) and (4)); the § 31-235 rule for involuntarily
    retired claimants aged 62 or older; the other disqualifications of
    § 31-236; offsets for pensions, severance and other deductible payments;
    the § 31-229 exclusion of services performed in lieu of delinquent
    municipal taxes; mid-year changes in dependents and a spouse living apart
    from the claimant; the dependency allowance approximations listed in
    ct_ui_dependent_allowance; Extended Benefits and other extensions
    (§§ 31-232b to 31-232k); training extensions; and Shared Work.

    Microsimulation limitation: the wage and earnings inputs
    (ct_ui_high_quarter_wages, ct_ui_second_high_quarter_wages,
    ct_ui_base_period_wages, ct_ui_gross_weekly_earnings and
    ct_ui_construction_worker) and the two claim-history inputs above default
    to 0 or false and are not imputed in the national dataset, so the program
    is inert in dataset runs and produces nonzero benefits only when those
    inputs are supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Connecticut unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ct_ui_monetarily_eligible"
    reference = (
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231b",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-230",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-229",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-228",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-231a",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-234",
        # The test for a later benefit year, and the wages it counts
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-236",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-232b",
        "https://www.cga.ct.gov/current/pub/chap_567.htm#sec_31-222",
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_31Subtitle_31-236Section_31-236-55",
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_31Subtitle_31-222Section_31-222-13",
        # Abstracts of Board of Review decisions
        "https://ctdoladlib.ct.gov/",
        # 153 Conn. 691, 21 Conn. Supp. 144 and 21 Conn. Supp. 203
        "https://law.justia.com/cases/connecticut/supreme-court/1966/153-conn-691-2.html",
        "https://www.courtlistener.com/opinion/3358537/",
        "https://www.courtlistener.com/opinion/3349620/",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8502",
        "https://www.law.cornell.edu/uscode/text/5/8521",
        # The other sections of chapter 567 named above
        "https://www.cga.ct.gov/current/pub/chap_567.htm",
        # Connecticut's benefits guide and its 2023 maximum rate notice
        "https://portal.ct.gov/dolui/benefits-booklet/benefits-booklet---a-guide-to-collecting-benefits-in-connecticut",
        "https://portal.ct.gov/dol/communications/press-room/2023/ct-dept-of-labor-unemployment-benefit-maximum-rate-goes-up",
        "https://oui.doleta.gov/unemploy/pdf/uilawcompar/2023/monetary.pdf#page=26",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ct.dol.unemployment_insurance
        weekly_payable = person("ct_ui_weekly_payable", period)
        dependent_allowance = person("ct_ui_dependent_allowance", period)
        maximum_benefit_amount = person("ct_ui_maximum_benefit_amount", period)
        paid_weeks = person("ct_ui_paid_weeks", period)
        benefits = min_(weekly_payable * paid_weeks, maximum_benefit_amount)
        # The weekly allowance counts for neither filer what the other's
        # payments rule out. Add that for weeks in which only one is paid.
        # Designated children already count against both limits.
        filer = filers(person, period)
        tax_unit = person.tax_unit
        paid = filer & (paid_weeks > 0)
        other_paid = tax_unit.sum(paid) - paid > 0
        spouse = person("is_tax_unit_spouse", period)
        shared = where(
            spouse & can_claim_shared_children(person, period),
            person("ct_ui_shared_children", period),
            0,
        )
        # Regs., Conn. State Agencies § 31-222-15 counts a disabled or
        # pregnant spouse who has worked.
        disabled_or_pregnant = filer & (
            person("is_disabled", period) | person("is_pregnant", period)
        )
        partner = spouse_index(person, period)
        nonworking_spouse = (partner >= 0) & (paid & disabled_or_pregnant)[partner]
        returns = tax_unit.reference_entity.members_entity_id
        separate = nonworking_spouse & (returns != returns[partner])
        single_allowance = capped_allowance(
            person,
            period,
            p.dependents,
            dependent_allowance
            + (where(other_paid, shared, 0) + nonworking_spouse) * p.dependents.amount,
        )
        extra = single_allowance - dependent_allowance
        single_weeks = weeks_without_other_filer(person, period, paid_weeks)
        single_weeks = where(
            separate,
            weeks_without_separate_spouse(person, period, paid_weeks, partner),
            single_weeks,
        )
        return benefits + dependent_allowance * paid_weeks + extra * single_weeks


def weeks_without_separate_spouse(person, period, paid_weeks, partner):
    """Apply weeks_without_other_filer's overlap rule across returns."""
    days = person("unemployment_insurance_benefit_year_start_day", period)
    dated = (days != 0) & (days[partner] != 0)
    elapsed = benefit_year_start_dates(days, period) - np.datetime64(period.start.date)
    open_days = where(days < 0, -days % 7, 0)
    begins = where(dated, (elapsed.astype(int) - open_days) / 7, 0)
    ends = begins + paid_weeks
    overlap = max_(min_(ends, ends[partner]) - max_(begins, begins[partner]), 0)
    overlap = where(dated, np.ceil(np.round(overlap, 4)), overlap)
    return max_(paid_weeks - overlap, 0)
