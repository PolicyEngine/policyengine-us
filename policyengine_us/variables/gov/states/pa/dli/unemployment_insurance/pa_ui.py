from policyengine_us.model_api import *


class pa_ui(Variable):
    """Annual Pennsylvania regular Unemployment Insurance under 43 P.S. §§ 753, 801, and 804.

    One claim per year is modeled. A claim crossing January 1 is restarted, so balances and a served waiting week do not carry over. Parameters are read January 1; no sourced mid-2026 change is encoded. Section 404(c) limits the total account to the weekly rate times credit weeks (maximum 26), not the count of partial-benefit weeks, so partial weeks may exceed pa_ui_max_weeks until the dollar account is exhausted. The first otherwise eligible week is unpaid under § 401(e).

    Not modeled: alternate or extended base periods (including the injury alternate base year); nonmonetary eligibility; disqualifications; vacation, severance, pension, and workers' compensation offsets; Extended Benefits; training extensions; work sharing; disabled adult dependent children; exact support tests; variable weekly earnings; benefit-year boundaries; and changes from any unidentified 2023-2026 amendment. The statute is cited through L&I's 2022 reprint, which says it is not an official copy, plus Act 55 of 2025. Wage inputs default to zero and are not imputed, so the program is inert in dataset runs.
    """

    value_type = float
    entity = Person
    label = "Pennsylvania Unemployment Insurance"
    unit = USD
    definition_period = YEAR
    defined_for = "pa_ui_monetarily_eligible"
    reference = (
        "https://www.pa.gov/content/dam/copapwp-pagov/en/dli/documents/uc/uc_law.pdf#page=15",
        "https://www.palegis.us/statutes/unconsolidated/law-information/view-statute?txtType=PDF&SessYr=2025&ActNum=0055.&SessInd=0#page=3",
        "https://www.pa.gov/agencies/dli/resources/for-claimants-workers/benefits-information/using-the-uc-system/claimant-faqs/eligibility-faqs.html",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.pa.dli.unemployment_insurance
        weeks = max_(person("weeks_unemployed", period) - p.duration.waiting_weeks, 0)
        return min_(
            person("pa_ui_weekly_payable", period) * weeks,
            person("pa_ui_maximum_benefit_amount", period),
        )
