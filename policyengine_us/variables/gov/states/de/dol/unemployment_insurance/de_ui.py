from policyengine_us.model_api import *


class de_ui(Variable):
    """Annual Delaware Unemployment Insurance benefit. Implements monetary
    eligibility (19 Del. C. § 3315(6)a.), the weekly benefit amount
    (§ 3313(t)) with the § 3315(6)a. shortfall reduction, the partial weekly
    benefit (§ 3313(m), § 3302(26)), the maximum benefit amount (§ 3313(o)),
    and the 2014-2016 one-week waiting period (79 Del. Laws c. 173), which no
    longer applies.

    Section 3313(o) caps the total amount of benefits in a benefit year, not
    the number of weeks paid, so a claimant drawing reduced partial benefits
    keeps receiving them until the maximum benefit amount is used up or the
    benefit year ends. The annual benefit is therefore the weekly payable
    amount times the weeks claimed (less any waiting week), capped by the
    maximum benefit amount, with no separate cap on weeks.

    weeks_unemployed counts only weeks of unemployment as 19 Del. C.
    § 3302(26) defines them: a week in which the claimant "performs no
    services and with respect to which no wages are payable", or a "week of
    less than full-time work" in which wages payable are less than the weekly
    benefit amount plus the greater of $10 or 50% of it. A full-time week is
    not a week of unemployment and belongs in neither weeks_unemployed nor
    de_ui_gross_weekly_earnings, which describes the wages of a
    representative claimed week. Count every otherwise qualifying week under
    § 3302(26). That includes a week after a layoff from a full-time job in
    which the claimant continues unchanged work at a separate part-time job;
    the wages payable from that job go in de_ui_gross_weekly_earnings
    (Delaware DOL employer FAQs). A cut in a claimant's established
    part-time hours can also qualify (Annand v. Unemployment Insurance Appeal
    Board, Del. Super. Ct. 2011). 19 DE Admin. Code 1202 § 22.1 supplies the
    definition for the partial claim procedure of a worker still attached to
    the employer: a "partially unemployed individual" is "still employed by
    his or her employer but worked less than his or her regular full-time
    hours because of the lack of full-time work". Ordinary fluctuations in an
    as-needed schedule do not establish eligibility by themselves: Sheene v.
    Unemployment Insurance Appeal Board (Del. Super. Ct. 2023) applied § 22.1
    to deny a same-employer part-time worker who had no guaranteed hours.

    Each set of inputs describes one claim whose benefit year the simulated
    calendar year covers, starting from the full maximum benefit amount.
    Variables read parameters on January 1 of the year, so a YEAR run applies
    a mid-year change to the whole calendar year in which it covers most
    days: the $400 weekly maximum for benefit years beginning June 30, 2019
    applies to all of 2019, and the $450 maximum for benefit years beginning
    April 2, 2023 applies to all of 2023. No other parameter has changed
    mid-year since the model's 2004 start.

    Not modeled: the § 3302(3) alternate base period (the 4 most recent
    completed quarters) for claimants with insufficient wages in the regular
    base period; the § 3315(6)b. rule requiring new work and wages of 10 times
    the new weekly benefit amount before a second benefit year; non-monetary
    eligibility under § 3315(1)-(4) (registration, weekly claims, able,
    available and actively seeking work, reemployment services); the § 3314
    disqualifications; the § 3313(p) pension, annuity, disability and
    workers' compensation offsets and any severance pay effects; the
    § 3313(q)-(r) child support and food stamp withholding; the § 3316
    seasonal employment limits; the § 3315(7) between-terms rules for
    educational employees; Extended Benefits and any other additional weeks
    during high unemployment, training extensions, and short-time
    compensation (work sharing); emergency (COVID-era) waivers; special
    worker coverage rules, including American-vessel crews under
    § 3302(14)(F); the § 3302(5)
    benefit-year extension of up to 6 days and the seven-day week of 19 DE
    Admin. Code 1202 § 10.1.2; combined-wage and interstate claims; and a
    claim whose benefit year crosses January 1. The model carries no
    remaining balance, prior payments or served waiting week from one
    calendar year into the next, so simulating such a claim year by year
    starts each year from the full maximum benefit amount and can pay more
    than § 3313(o) allows for the one benefit year. The model also assumes
    the same weekly earnings in every week claimed.

    Microsimulation limitation: the wage inputs (high quarter, second high
    quarter and base-period wages, and gross weekly earnings) and
    weeks_unemployed default to 0 and are not imputed in the national
    dataset, so the program is inert in dataset runs and produces benefits
    only when those inputs are supplied through the household calculator.
    """

    value_type = float
    entity = Person
    label = "Delaware unemployment insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "de_ui_monetarily_eligible"
    reference = (
        # 19 Del. C. §§ 3313(m), (o), (t), 3315(5), (6)a.
        "https://delcode.delaware.gov/title19/c033/sc02/index.html",
        # 19 Del. C. § 3302(5), (26), benefit year and unemployment
        "https://delcode.delaware.gov/title19/c033/sc01/index.html",
        "https://legis.delaware.gov/SessionLaws/Chapter?id=16195",
        "https://labor.delaware.gov/divisions/unemployment-insurance/claimant-faqs/",
        # 19 DE Admin. Code 1202 § 22.1, partially unemployed individual
        "https://regulations.delaware.gov/api/AdminCode/title19/1202/d27f654d-b58c-4057-95cc-ff7e8c264e59#page=10",
        # Partial benefits after a full-time layoff with a continuing part-time job
        "https://labor.delaware.gov/divisions/unemployment-insurance/employer-faqs/",
        # Annand v. Unemployment Insurance Appeal Board (2011), reduced part-time hours
        "https://courts.delaware.gov/opinions/download.aspx?ID=157380#page=4",
        # Sheene v. Unemployment Insurance Appeal Board (2023), as-needed hours
        "https://courts.delaware.gov/Opinions/Download.aspx?id=348980#page=7",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance
        weekly_payable = person("de_ui_weekly_payable", period)
        maximum_benefit_amount = person("de_ui_maximum_benefit_amount", period)
        weeks_unemployed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
