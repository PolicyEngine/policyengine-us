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
    compensation (work sharing); the § 3302(5) benefit-year extension of up
    to 6 days and the seven-day week of 19 DE Admin. Code 1202 § 10.1.2;
    combined-wage and interstate claims. The model treats the benefit year as
    the calendar year and assumes the same weekly earnings in every week
    claimed.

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
        "https://legis.delaware.gov/SessionLaws/Chapter?id=16195",
        "https://labor.delaware.gov/divisions/unemployment-insurance/claimant-faqs/",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.de.dol.unemployment_insurance
        weekly_payable = person("de_ui_weekly_payable", period)
        maximum_benefit_amount = person("de_ui_maximum_benefit_amount", period)
        weeks_unemployed = max_(person("weeks_unemployed", period), 0)
        weeks_paid = max_(weeks_unemployed - p.waiting_weeks, 0)
        return min_(weekly_payable * weeks_paid, maximum_benefit_amount)
