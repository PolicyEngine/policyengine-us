from policyengine_us.model_api import *


class pa_ui(Variable):
    documentation = """
    Annual Pennsylvania regular Unemployment Insurance benefit under the
    Unemployment Compensation Law (43 P.S. § 751 et seq.).

    Formula chain. pa_ui_weekly_benefit_amount sets the weekly benefit rate
    from the benefit table or 50% of the full-time weekly wage and applies
    the qualifying-wage tests and redeterminations of § 404(a)-(c).
    pa_ui_monetarily_eligible adds the $68 minimum (§ 404(a)(1)), 18 credit
    weeks (§ 404(c)) and, for a claimant with an earlier benefit year, the
    requalifying test of § 4(w)(2). pa_ui_maximum_benefit_amount is the rate
    times credit weeks, up to 26 (§ 404(c)). pa_ui_weekly_compensation deducts
    earnings above the partial benefit credit (§§ 4(m.3), 4(u), 404(d)).
    pa_ui_weekly_payable adds the dependents' allowance (§ 404(e)(3)) and
    applies the solvency reduction with its $302 floor (§ 404(e)(4)).

    Weeks. The first week of unemployment is an unpaid waiting week
    (§ 401(e)(1); L&I: "Benefits are not payable for the waiting week"), so
    paid weeks are weeks_unemployed less one. Section 404(c) entitles the
    claimant to "the amount appearing in Part B on said line multiplied by
    the number of credit weeks", a dollar total, and § 404(e)(4)(ii) charges
    the account each week's compensation "without regard to the reduction".
    A full-week claimant is therefore paid for at most pa_ui_max_weeks weeks.
    A partial claimant draws less each week and keeps drawing until the
    account is used up: the dependents' allowance stops after
    pa_ui_max_weeks payments (§ 404(e)(3)), later weeks pay the reduced
    compensation alone, and the last week pays the account's remaining
    balance, reduced.

    Years. Parameters are read on January 1. The 2026 benefit table
    (56 Pa.B. 448) applies to benefit years beginning on or after January 1,
    2026, and the model has no Pennsylvania values before 2026. The 3.2%
    reduction is L&I's rate for 2023 through 2027 and applies in a year
    whose preceding July 1 trigger percentage is under 250% (§ 301.8(b)), as
    the July 1, 2025 trigger was. No change during 2026 is known. L&I had
    not published a 2027 table by December 10, 2026, so 2027 and later runs
    carry the 2026 values forward.

    One claim a year. Inputs describe one claim whose benefit year the
    simulated calendar year covers. A claim crossing January 1 is computed as
    a new claim in each year, with a new waiting week and a full account. The
    claim-history inputs do carry over: a later year without its own values
    keeps the last ones entered. For a claim that continues past January 1,
    keep the history it was filed with. For a different claim, enter that
    claim's own history, or set the history inputs to false and zero if it is
    a first claim.

    Inputs. pa_ui_high_quarter_wages, pa_ui_base_period_wages and
    pa_ui_credit_weeks describe the standard base year;
    pa_ui_full_time_weekly_wage is optional. pa_ui_gross_weekly_earnings
    describes one representative claimed week and applies to every claimed
    week. weeks_unemployed counts weeks of unemployment as § 4(u) defines
    them, the waiting week included; a week of full-time work, or with
    earnings of at least the weekly benefit rate plus the partial benefit
    credit, is not one.

    Later benefit years. A claimant whose earlier benefit year has ended needs
    wages from covered work, done after that year began and before the new
    application was filed, of at least six times that year's weekly benefit
    rate (§ 4(w)(2)). Failing the test means the application is not valid, so
    there are no benefits. Enter that history in
    unemployment_insurance_has_prior_benefit_year,
    unemployment_insurance_prior_weekly_benefit_amount and
    unemployment_insurance_insured_wages_since_prior_benefit_year;
    unemployment_insurance_received_in_prior_benefit_year also marks an
    earlier year. The defaults describe a first claim.
    - Which earlier year: the most recent one set up under Pennsylvania's law,
      even if it paid nothing, for example because of how the job ended. An
      application refused as not valid, for example for too little base-year
      pay, set up no benefit year, and a year cancelled when the claimant
      withdrew the application (34 Pa. Code § 65.56) should not count either.
    - Another state's benefit year: the test covers years set up under
      Pennsylvania's law, a combined-wage claim that Pennsylvania paid
      included. Leave the history inputs at their defaults if every earlier
      year was under another state's law.
    - Prior rate: enter the full weekly benefit rate from the latest notice of
      financial determination for that year, before the 3.2% reduction and any
      deduction for earnings, and without the dependents' allowance. The law
      does not say which rate applies if it was corrected after the year
      ended; using the latest notice then is the model's choice. A claimant
      with an earlier year whose rate is left at zero gets no benefits.
    - Wages to leave out: self-employment income, and pay received since that
      year began for work done before it began.
    - Work in another state or for the federal government: the law does not
      settle whether work that Pennsylvania's law does not itself cover
      counts. Section 4(l)(2)(B) leaves work done outside Pennsylvania out of
      "employment" if contributions on it are required and paid under another
      state's unemployment law, and § 4(l)(4)(6) leaves out federal service.
      But § 4(l)(6), "Notwithstanding any of the other provisions" of
      § 4(l), deems work subject to the federal unemployment tax to be
      employment. Wages under another state's or the federal law also count as
      wages for employment where an arrangement the department has made under
      § 312(c) covers them; that section only authorizes such arrangements,
      and we found none that names this test. The model counts whatever is
      entered.
    - Work after the new application is filed does not count. A claimant can
      apply again after earning enough; then describe the later application.
    - Do not mark this claim's own benefit year as an earlier one when the
      claim crosses January 1.

    Sources. Section 4(w)(2) is cited from the General Assembly's text of the
    law, as amended. The rest of the statute is cited from L&I's 2022 reprint,
    which says it is not an official copy, and Act 55 of 2025. The Pennsylvania
    General Assembly's lists of 2023-2026 acts show no other act titled as
    amending the law; an amendment inside an act titled for another law is
    not ruled out. Source-conflict candidates:
    us-pa:ui-benefit-table-repeated-588-rate,
    us-pa:ui-dependent-allowance-both-spouses and
    us-pa:ui-requalifying-exact-amount.

    Not modeled: the alternate base year for a work-related injury;
    nonmonetary eligibility (§ 401(b), (d) and (f), and § 401(c) apart from
    the requalifying test); disqualifications (§ 402);
    vacation pay, severance pay and pension deductions (§ 404(d)(1)(ii)-(iii),
    (d)(2)); the infirmity exception for dependent children 18 and older and
    the support tests for dependents; weeks with different earnings;
    benefit-year boundaries; Extended Benefits and training extensions;
    shared work; and the calculation behind the maximum weekly benefit rate
    and the trigger percentage, which the model takes from L&I's published
    figures.

    Microsimulation limitation: the wage, credit-week, earnings and
    claim-history inputs default to zero or false and are not imputed, so this
    program is inert in dataset runs unless users supply them.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=121",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=159",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=160",
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?txtType=PDF&SessYr=2025&ActNum=0055.&SessInd=0#page=3",
        "https://www.pacodeandbulletin.gov/Display/pabull?file=/secure/pabulletin/data/vol56/56-3/88.html",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/eligibility-faqs.html",
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?txtType=PDF&SessYr=1936&ActNum=0001.&SessInd=2#page=18",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        weeks = max_(person("weeks_unemployed", period) - p.duration.waiting_weeks, 0)
        allowance_weeks = person("pa_ui_max_weeks", period)
        account = person("pa_ui_maximum_benefit_amount", period).astype(int)
        charge = person("pa_ui_weekly_compensation", period).astype(int)
        payable = person("pa_ui_weekly_payable", period)
        kept_share = 10_000 - int(round(p.wba.solvency_reduction * 10_000))
        drawing = charge > 0
        # Weeks whose full charge the account covers, and what is left after.
        charged_weeks = where(drawing, account // max_(charge, 1), 0)
        balance = account - charged_weeks * charge
        with_allowance = min_(weeks, allowance_weeks) * payable
        without_allowance = max_(min_(weeks, charged_weeks) - allowance_weeks, 0) * (
            charge * kept_share // 10_000
        )
        last_payment = where(
            drawing & (weeks > charged_weeks), balance * kept_share // 10_000, 0
        )
        return with_allowance + without_allowance + last_payment
