from policyengine_us.model_api import *


class ca_ui(Variable):
    documentation = """
    Annual California regular Unemployment Insurance benefit.

    Implements monetary eligibility and maximum benefit dollars (§ 1281), the
    test for a later benefit year (§§ 1277 to 1277.5), weekly benefit amount
    (§ 1280), partial benefits (§§ 1252, 1279), the one-week unpaid waiting
    period (§ 1253(d)), and the benefit year (§ 1276). Section numbers are from
    the Unemployment Insurance Code. The maximum number of full-benefit-week
    equivalents is 26, with fewer when the base-period wages cap binds; no
    separate minimum duration is imposed, and partial benefit weeks may
    continue until the award runs out or the benefit year ends.

    The caller supplies covered earnings, excluding payments specified in
    § 1279(c). The model assumes one new claim and constant weekly earnings
    throughout the claimed unemployment period, without tracking claim dates or
    separate benefit-year balances. For a later claim, the caller also supplies
    the history of the earlier one.

    Later benefit years. "[I]f the base period of a new claim includes wages
    which were paid prior to the effective date of, and not used in the
    computation of the award for, a previous valid claim, the new claim shall
    only be valid if, during the 52-week period beginning with the effective
    date of the previous valid claim", the claimant "earned or was paid
    sufficient wages to meet the eligibility requirements of subdivision (a) of
    Section 1281 and performed some work" (§ 1277(a)). After an earlier claim
    on the alternate base period, § 1277.1 asks for the same pay and work
    whether or not there are such unused wages. The pay needed is at least
    $1,300 in the highest quarter, or at least $900 in that quarter and a total
    of at least 1.25 times it. A claimant who falls short gets no benefits,
    but failing this test does not change ca_ui_weekly_benefit_amount.

    Enter that history in unemployment_insurance_has_prior_benefit_year,
    ca_ui_high_quarter_wages_in_prior_benefit_year,
    unemployment_insurance_wages_since_prior_benefit_year (total pay from any
    work) and unemployment_insurance_insured_wages_since_prior_benefit_year
    (the covered part of it). The model reads the larger of the last two, not
    their sum. Mark ca_ui_exempt_from_requalifying_test where the test does not
    apply. unemployment_insurance_received_in_prior_benefit_year also marks an
    earlier year. unemployment_insurance_prior_weekly_benefit_amount is not
    used, so a correction to that amount changes nothing. The defaults describe
    a first claim. Where the shared inputs' own notes differ from these, follow
    these for California.
    - Which earlier claim: the most recent valid California claim before this
      one, however long ago, and even if it paid nothing: §§ 1277 and 1277.1
      ask about a valid claim, not a paid one. Include a combined-wage claim
      that California paid. Leave out an application found invalid, which set
      up no benefit year.
    - Another state's claim, and a claim that was canceled: whether these count
      is not settled. The model's choice is to leave both out.
    - Which weeks: the 52 weeks from the Sunday of the week in which the
      earlier claim was filed (§ 1276; 22 CCR § 1253-1), or of an earlier week
      if the state backdated it. They end on a Saturday. Count pay from these
      weeks only, although the shared inputs' notes run to the day the new
      claim was filed. Later work never helps, whether it comes before or after
      the new claim is filed.
    - Pay to count: "any and all compensation for personal services performed
      as an employee", if it was earned in those weeks or paid in them. Count
      each amount once. Include work in any state, covered or not, part-time
      work while drawing benefits, commissions, bonuses, tips reported in
      writing to the employer (§ 927) and the cash value of noncash pay. Do not
      stop at the taxable wage base. Include this pay whether or not it falls
      in the new base period.
    - A job that never stopped: count it. The law asks for some work in those
      weeks, not for a return to work, so that is how the model reads it.
    - Some work: the claimant must also have worked in those weeks. Any amount
      of paid work is enough. Self-employment is work too, and so are services
      that the claimant was ready, willing and able to do but was
      "involuntarily prevented" from doing by the employer (22 CCR
      § 1277-2(a)). If there was none of these, enter zero in all three pay
      inputs, whatever pay arrived. The model cannot check this. Sick,
      vacation, severance and in-lieu-of-notice pay is not pay for work here,
      but standby and call-in pay is (22 CCR § 1277-2(b)).
    - Self-employment income: leave it out of the pay, unless the claimant had
      elected coverage. It is not pay "as an employee".
    - Disability benefits and workers' compensation: twice the amount the
      claimant was entitled to in those weeks counts as pay (§ 1277.5),
      whether or not the earlier claim paid. This covers state disability
      insurance, workers' compensation, and benefits under an employer's
      liability law or another state's or the federal government's disability
      insurance law. Add it to the quarter it covers and to the total, but
      only if the claimant also did some work, as described above. Never add
      it to the base-period inputs. The Appeals Board has counted the benefits
      in fact paid, not a larger award that the claimant was not eligible for
      or did not claim (P-B-71). In 2019 a court of appeal held that the
      doubling is open to someone who had been paid unemployment benefits, but
      refused the claim because nothing showed paid work in those weeks (No.
      H043742).
    - Pay to leave out: vacation and sick pay "earned but not paid for services
      performed prior to termination of employment" (§§ 1265.5 and 1265.7);
      holiday pay "earned but not paid prior to an indefinite layoff, or
      termination of employment, or commencement of unemployment caused by
      disability" (§ 1265.6); payments under an employer's plan "for the
      purpose of supplementing unemployment compensation benefits" (§ 1265);
      and business expenses (§ 929). Vacation, sick and holiday pay during a
      job that continues counts, as EDD's benefit guide (MI 15) reads the law.
    - Other payments that §§ 931 to 938.7 leave out of "wages", on conditions
      those sections give: employer-plan payments for workers' compensation,
      sickness, medical costs, retirement or death; the worker's Social
      Security tax, if the employer pays it for domestic or farm work; noncash
      pay for work outside the employer's trade or business; moving expenses;
      some education, dependent care and cafeteria benefits; and payments to
      survivors after the year of death. Whether those sections limit § 1277,
      which has its own definition, is not settled. The model counts whatever
      is entered.
    - Reserve and National Guard training, and emergency state active duty: not
      settled. Section 938.5 leaves this pay out of "wages", but § 1277 counts
      "any and all compensation", and EDD's guide counts it. The model's choice
      is to count it.
    - Federal civilian work and active military service count, as the model
      reads that definition, whatever the new claim is based on. Whether to
      measure active service in those weeks by actual pay or by the federal
      schedule is not settled. The model counts whatever is entered.
      ca_ui_base_period_wages says how to enter federal service in the base
      period.
    - Back pay and pay in lieu of notice: EDD's guide counts both as pay, and
      the model counts whatever is entered. Whether back pay is also pay for
      work is not settled. EDD's guide says it is. 22 CCR § 1277-2(b) leaves it
      out, but § 1277-2(a) counts services that the employer prevented.
    - Also not settled: tips not reported to the employer; severance outside a
      § 1265 plan; jury and witness fees, which EDD's guide counts; and whether
      Paid Family Leave or Social Security disability benefits are doubled. The
      model counts whatever is entered.
    - The first week: count work and pay from its Sunday on, even before the
      day of filing. No decision on those days was found, so that is the
      model's reading.
    - A claim that fails the test is not valid and starts no benefit year. The
      claimant can file again, but later work does not cure the shortfall.
      Under § 1277, a later claim can succeed once its base period holds no
      unused earlier wages: describe that claim with the same earlier year,
      and mark ca_ui_exempt_from_requalifying_test true. § 1277.1 has no such
      limit.

    Claims that continue past January 1, and later claims. Each calendar year
    is worked out on its own. The model charges a new waiting week and gives a
    new maximum benefit in each one, whatever the claim has already used.
    - The claim history carries over: a later year without its own values keeps
      the last ones entered, in the same dollars. For a continuing claim, keep
      the history it was filed with, and do not mark the claim's own benefit
      year as an earlier one.
    - Enter ca_ui_high_quarter_wages and ca_ui_base_period_wages again for the
      new year. Unlike the claim history, they grow with incomes when carried
      over, which can raise the weekly benefit amount and the maximum benefit.
    - Also enter the new year's own weeks_unemployed, which otherwise keeps the
      last number entered, and ca_ui_gross_weekly_earnings, which grows with
      incomes when carried over, so enter it even if it has not changed.
    - The highest weekly benefit has been $450 since January 2005, and the
      $1,300 and $900 amounts have not changed since 1992, so a new year has
      not moved them.
    - For a different claim, enter that claim's own history. If the claim
      described before it was valid, its benefit year is now the earlier one,
      even if it paid nothing. If that claim failed the test, keep the same
      earlier year. Enter every history input again, with false or zero for one
      that does not apply: each keeps the last value entered. Set the history
      inputs to false and zero only if no valid California claim came before.

    Not modeled: alternate and extended base periods; non-monetary eligibility
    (including less-than-full-time work, availability and work search);
    disqualifications; pension, severance, workers' compensation and other
    offsets; Extended Benefits and training extensions; work sharing;
    combined-wage and interstate claims; waiting-period emergency waivers and
    carryover between benefit years (§ 1254); overlapping claim years; and the
    special unemployment rules for jury or witness service.

    Microsimulation limitation: quarterly and base-period wage inputs, weekly
    earnings and the claim-history inputs default to 0 or false and are not
    imputed in the national dataset, so the program is inert in dataset runs
    and produces nonzero benefits only when the necessary inputs are supplied.
    """

    value_type = float
    entity = Person
    label = "California unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "ca_ui_monetarily_eligible"
    reference = (
        "https://www.leginfo.ca.gov/pub/07-08/bill/asm/ab_0751-0800/ab_798_bill_20071005_chaptered.html",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1253.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1276.",
        "https://edd.ca.gov/siteassets/files/pdf_pub_ctr/de2320.pdf#page=3",
        # The test for a later benefit year
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.1.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1277.5.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1275.",
        "https://www.law.cornell.edu/regulations/california/22-CCR-1277-2",
        "https://edd.ca.gov/en/UIBDG/Miscellaneous_MI_15",
        "https://cases.justia.com/california/court-of-appeal/2019-h043742.pdf#page=15",
        "https://cases.justia.com/california/court-of-appeal/2019-h043742.pdf#page=18",
        "https://cuiab.ca.gov/precedent-decisions-1100-1299/",
        # The day a claim begins, and backdating
        "https://www.law.cornell.edu/regulations/california/22-CCR-1253-1",
        "https://edd.ca.gov/en/UIBDG/Miscellaneous_MI_10",
        # Pay left out of wages
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1265.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1265.5.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1265.6.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1265.7.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=927.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=929.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=931.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=933.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=934.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=935.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=936.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=937.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=938.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=938.3.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=938.5.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=938.7.",
        # The other sections named above
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1252.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1254.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1279.",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?lawCode=UIC&sectionNum=1280.",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.edd.unemployment_insurance.duration
        weekly_payable = person("ca_ui_weekly_payable", period)
        mba = person("ca_ui_maximum_benefit_amount", period)
        weeks_unemployed = person("weeks_unemployed", period)
        weeks_paid = clip(
            weeks_unemployed - p.waiting_weeks,
            0,
            p.benefit_year_weeks - p.waiting_weeks,
        )
        return min_(weekly_payable * weeks_paid, mba)
