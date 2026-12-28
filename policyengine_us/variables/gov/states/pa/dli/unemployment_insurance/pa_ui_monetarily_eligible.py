from policyengine_us.model_api import *


class pa_ui_monetarily_eligible(Variable):
    """Monetary eligibility under Pennsylvania Unemployment Compensation Law §§ 4(w)(2), 401(a), (c) and 404(a)(1), (c) (43 P.S. §§ 753(w)(2), 801, 804).

    A claimant qualifies with a weekly benefit rate of at least $68
    (§ 404(a)(1)) that base-year wages qualify for under § 404(c), and 18 or
    more base-year credit weeks (§ 404(c)). pa_ui_weekly_benefit_amount
    applies the qualifying-wage test, the § 404(a)(2)-(3) redeterminations
    and, on the table's top line, § 401(a)(2)'s test that at least 37% of
    base-year wages were paid outside the highest quarter; it is zero when
    base-year wages qualify for no rate. Below the top line, qualifying wages
    already meet the 37% test, and § 401(a)(2) does not apply to a
    § 404(a)(3) rate. Act 55 of 2025 moved § 404(e)(2)(v), with its
    alternative to the 37% test, to calendar years 2029 and later.

    Section 401(c) pays only a claimant who "Has made a valid application for
    benefits with respect to the benefit year". After an earlier benefit year,
    § 4(w)(2) makes an application valid only if the claimant also meets the
    requalifying test, in pa_ui_meets_requalifying_test.
    """

    value_type = bool
    entity = Person
    label = "Monetarily eligible for Pennsylvania UI"
    definition_period = YEAR
    defined_for = StateCode.PA
    reference = (
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?txtType=PDF&SessYr=1936&ActNum=0001.&SessInd=2#page=18",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=119",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=121",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=132",
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=133",
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?txtType=PDF&SessYr=2025&ActNum=0055.&SessInd=0#page=3",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        rate = person("pa_ui_weekly_benefit_amount", period)
        credit_weeks = person("pa_ui_credit_weeks", period)
        return (
            (rate >= p.wba.min_amount)
            & (credit_weeks >= p.eligibility.min_credit_weeks)
            & person("pa_ui_meets_requalifying_test", period)
        )
