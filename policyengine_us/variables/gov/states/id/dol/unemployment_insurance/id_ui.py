from policyengine_us.model_api import *


class id_ui(Variable):
    documentation = """
    Annual Idaho regular unemployment insurance benefit.

    Later benefit years. "No claimant is eligible to receive benefits in two
    (2) successive benefit years unless, after the beginning of the first
    benefit year during which he received benefits, he performed service and
    earned an amount equal to no less than six (6) times the weekly benefit
    amount established during the first benefit year" (Idaho Code
    § 72-1366(16)). A claimant who falls short gets no benefits. Failing this
    test does not change id_ui_weekly_benefit_amount. Enter that history in
    unemployment_insurance_received_in_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_wages_since_prior_benefit_year; insured wages
    entered in unemployment_insurance_insured_wages_since_prior_benefit_year
    count too, and the model reads the larger of the two totals. The defaults
    describe a first claim. Where those inputs' own notes differ from these,
    follow these for Idaho.
    - Which earlier year: the most recent Idaho one before this claim. Mark
      unemployment_insurance_received_in_prior_benefit_year true if Idaho paid
      any part of any week of it, on a combined-wage claim too (20 C.F.R.
      § 616.8(a)). A year that paid nothing, or in which the claimant served
      only the unpaid waiting week, does not trigger the test: benefits are
      "the money paid to an individual with respect to his unemployment"
      (§ 72-1307).
    - Not settled about that year, so these are the model's choices. If it paid
      nothing but an older year did, leave the input false: the model reads
      "successive" as next in order, and the unpaid year comes between. If it
      paid benefits but ended long ago, it still counts, because it is still
      the one before. If it was under another state's law, skip it and use the
      most recent Idaho one. If its benefits were later repaid, it still
      counts, unless the claim itself was canceled after that (IDAPA
      09.01.30.200). If it paid only extended or federal benefits, it counts.
    - Prior weekly benefit amount: the full amount set for that year, before
      any cut for earnings. If it changed during that year, enter the last
      one. If the state corrected it after that year ended, as § 72-1368(4)(b)
      can allow, enter the corrected one; the law does not settle that case,
      so this is the model's choice. The new claim's amount plays no part. If you leave the prior
      amount at zero, the test uses the highest weekly maximum in force
      before this calendar year. Enter the actual amount if pay falls short, or
      if the claim began last year and
      unemployment_insurance_benefit_year_start_day is negative. Such a claim
      gets nothing without it, because the claim may have used up its benefits.
    - First day: count work from the Sunday that began that year. It is
      normally the Sunday of the week the claim was filed, so work earlier in
      that week counts too (§§ 72-1308 and 72-1330; IDAPA 09.01.30.425.03).
      The state's web page says the Sunday after; the model follows the
      statute.
    - Pay to count: gross pay for any work done since then, in any state,
      whether or not unemployment insurance covers the job. The rule asks for
      service, not covered employment, so jobs that § 72-1316A exempts count.
      Include part-time work while drawing benefits, and commissions, bonuses
      and tips for work done since then. The rule says "earned", which the
      model reads to include pay not yet received. Section 72-1328(1)(j) counts
      tips as wages only if they come to $20 or more a month and are reported
      to the employer in writing. Whether other tips count here is not settled;
      the model counts whatever is entered.
    - Self-employment: include pay for your own services. If you own the
      business, count either what customers paid for them or what the business
      paid you for them, even as a drawing, but not both. The law does not
      settle this, so it is the model's choice. The state's claimant guide
      lists self-employment as work for weekly reports. Whether to count it
      before or after business costs is not settled either; the model counts
      whatever is entered.
    - Federal work: civilian and military service count. For military service,
      enter the pay and allowances in the federal schedule that 5 U.S.C.
      § 8521(a)(2) describes, not actual pay or basic pay alone. Use the pay
      grade at the latest discharge or release, and the schedule that applied
      when the first claim for the new benefit year was filed. Federal law
      sets that amount for a claim based on the service; using it for this
      test is the model's choice.
    - Pay to leave out: pay for work done before that Sunday, even if it is
      paid later, and pay for work not yet done. In 1986 the Idaho Supreme
      Court upheld a denial under an earlier wording of the rule. The
      claimant's proof was a $650 check, marked for services in "1985-1990",
      from a company he headed. On its face at least part of it was for future
      work, so he had not proved that he had earned enough (112 Idaho 104).
    - Pay not tied to work done since then: the law does not settle these, so
      leaving them out is the model's choice. They are severance, meaning pay
      given because the job ended; back pay for weeks not worked; vacation or
      other paid leave built up by earlier work; and pensions, disability
      payments, workers' compensation and unemployment benefits. Final wages,
      commissions and bonuses for work done since then are not severance: count
      them, and paid leave that such work built up.
    - Payments that are not wages: § 72-1328(2) lists those below. The rule
      does not say "wages", so the list does not bind this test, and leaving
      them out is the model's choice. They are employer-plan payments for
      medical costs, death, or sickness or accident disability (for the last,
      only those under a workers' compensation law); sickness, disability or
      medical payments made more than six calendar months after the last month
      worked; payments to or from a qualified trust, annuity or cafeteria plan,
      unless they pay someone for working for the trust; the employee's social
      security tax, if the employer pays it without deducting it; noncash farm
      pay that is small beside the cash wages or not meant as a cash
      equivalent; goodwill gifts and prizes for special occasions; signing
      bonuses; fees for periodic board meetings, unless exceedingly high; rent
      for the employee's own equipment, if the wages are reasonable and the
      employer's records keep the rent separate; stock or membership interests
      not issued for services; repaid expenses under an accountable plan;
      documented travel payments up to actual cost or the federal per diem; and
      fringe benefits that 26 U.S.C. § 132 keeps out of income and that bear no
      federal unemployment tax.
    - Payments to owners: the list also names drawings or advances by partners,
      or by members of a limited liability company taxed as a partnership or
      sole proprietorship, and any payment by a partnership to a partner or by
      a sole proprietorship to its owner. For these, follow the
      self-employment note above.
    - Work after the new claim is filed: the rule sets no last day, so count
      it. That is not settled: the 1986 decision speaks of service "until the
      time that he filed his application", though no later work was at issue.
      If later work is what meets the test, count in weeks_unemployed only the
      weeks after that, the unpaid waiting week included, because a waiting
      week must itself meet the test (§§ 72-1312(3) and 72-1329). Whether
      earlier weeks become payable is not settled; leaving them out is the
      model's choice.
    - A claim that fails the test: whether it still starts a benefit year is
      not settled. Section 72-1368(3)(a)(i) sets the year's first day once the
      base-period tests are met, which points to yes; §§ 72-1312(3) and
      72-1327A(1), read literally, point to no. The model takes the first
      reading, so keep describing the same claim until that year ends.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own.
    - The claim history carries over: a later year without its own values
      keeps the last ones entered, in the same dollars. For a continuing
      claim, keep describing the same earlier year, add pay earned since the
      entry was made, and do not mark the claim's own benefit year as an
      earlier one.
    - With several people in one simulation, once any of them has a value of an
      input for the later year, a blank for another counts as zero or false. So
      enter that input for all of them.
    - Leave id_ui_high_quarter_wages and id_ui_base_period_wages out for the new
      year, for everyone, or enter the same amounts for all. With the claim's
      start day entered as a negative number, the model keeps last year's.
      Without it they grow with incomes, as for a new claim.
    - Enter id_ui_gross_weekly_earnings again for the new year, and that year's
      own weeks in weeks_unemployed. Left out, the earnings grow with incomes,
      which can change the payments.
    - The model takes off a new waiting week and gives a new maximum benefit
      in each calendar year, whatever the claim has already used. The law
      gives one of each per benefit year (§§ 72-1329 and 72-1367(3)).
    - For a different claim, enter that claim's own history. If the claim
      described before it paid benefits, that claim's benefit year is now the
      earlier one. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if no Idaho benefit year came before the
      claim or the most recent one paid nothing.

    Maximum weekly benefit amount. The law fixes it when a claim is filed. A
    new maximum applies to claims filed from the first full week of January
    (§ 72-1367(2)), but the model uses the calendar year's. A claim filed from
    January 5, 2025 to January 3, 2026 keeps the $590 maximum, but the model
    applies $624 to its weeks in 2026. With high-quarter wages of $15,366 or
    more, it pays up to $34 a week too much, or up to $51 in a week with
    earnings. The maximum benefit is too high by the same share. In the same
    way, a claim filed before January 5, 2025 keeps an older maximum, which the
    model does not hold, but the model applies $590 to its weeks in 2025. None
    of this affects the test for a later benefit year.

    Not modeled: alternate and total-temporary-disability base periods;
    nonmonetary eligibility, other than the test for a later benefit year;
    disqualifications; pension, severance, workers' compensation, and other
    offsets; Extended Benefits and training extensions; work sharing; varying
    weekly earnings; benefit-year timing; ratios above 4.00; the unresolved
    official forecasted unemployment-rate series; and quarterly changes in the
    rate column within a benefit year under Idaho Code § 72-1367(3)(a)-(d),
    since one rate applies to the whole year. There is no dependent
    allowance. The wage, weekly and claim-history inputs default to zero or
    false and are not imputed, so this program is inert in dataset
    microsimulation runs.
    """

    value_type = float
    entity = Person
    label = "Idaho Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "id_ui_monetarily_eligible"
    reference = (
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1329/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1367/",
        # The test for a later benefit year
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1366/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1307/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1308/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1312/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1316A/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1327A/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1328/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1330/",
        "https://legislature.idaho.gov/statutesrules/idstat/Title72/T72CH13/SECT72-1368/",
        # Rules 200 and 425
        "https://files.dfm.idaho.gov/dfm-admin-website/rules/current/09/090130.pdf#page=4",
        "https://files.dfm.idaho.gov/dfm-admin-website/rules/current/09/090130.pdf#page=5",
        "https://www.labor.idaho.gov/unemployment-benefits/monetary-eligibility/",
        "https://www.labor.idaho.gov/wp-content/uploads/publications/UIClaimant_Booklet.pdf#page=14",
        # 112 Idaho 104
        "https://www.courtlistener.com/opinion/5340995/",
        "https://www.law.cornell.edu/cfr/text/20/616.8",
        "https://www.law.cornell.edu/uscode/text/5/8521",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.id.dol.unemployment_insurance
        weeks_paid = max_(person("weeks_unemployed", period) - p.waiting_weeks, 0)
        return min_(
            person("id_ui_weekly_payable", period) * weeks_paid,
            person("id_ui_maximum_benefit_amount", period),
        )
